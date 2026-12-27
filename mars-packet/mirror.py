#!/usr/bin/env python3
"""Read an mARScom v0.1 spool and mirror one row per packet into a separate file."""

from contextlib import closing
import argparse
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

import journal as j
import packets as p


def mirror(source, target, follow=False, interval=0.5):
    j.require(
        source.is_file() and source.resolve() != target.resolve(),
        "Choose an existing spool and a separate model",
    )
    j.require(
        target.suffix == ".pkt"
        and not target.is_symlink()
        and (not target.exists() or target.is_file()),
        "Choose a regular .pkt file",
    )
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as c:
        c.execute("pragma query_only=ON")
        stream = c.execute("select stream from identity where id=1").fetchone()
        j.require(
            stream and len(stream[0]) == 32 and all(x in "0123456789abcdef" for x in stream[0]),
            "Unknown spool",
        )
        stream = stream[0]
        with target.open("r+b" if target.exists() else "x+b", buffering=0) as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            d = p.Model(f.fileno(), 1)
            previous = None
            n = 0
            if os.fstat(f.fileno()).st_size:
                previous = p.inspect_model(d)
                n = previous["batch"]
                j.require(
                    previous["stream"] == stream and p.summary(previous)["rows"] == n,
                    "Wrong spool or packet geometry",
                )
                # Verify every pre-existing row against the source, including its capture time.
                count = 0
                for seq, stamp, text in c.execute(
                    "select seq, stamp, line from queue where seq<=? order by seq", (n,)
                ):
                    count += 1
                    meta, rows = p.unpack(d.read((count - 1) * (1 + p.LINK), 1))
                    j.require(
                        rows == [(seq, stamp, text.ljust(80))] and meta["first"] == count,
                        "Source conflict",
                    )
                j.require(count == n, "Missing earlier source rows")
            while True:
                records = c.execute(
                    "select seq, stamp, line from queue where seq>? order by seq limit 512", (n,)
                ).fetchall()
                if not records:
                    if not follow:
                        return
                    time.sleep(interval)
                    continue
                for seq, stamp, text in records:
                    j.require(seq == n + 1, "Gap in capture queue")
                    previous, receipt = p.send(d, [(stamp, text)], stream, previous, 1)
                    n += 1
                    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spool", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    try:
        mirror(args.spool, args.model, args.follow)
    except (ValueError, OSError, sqlite3.Error) as e:
        sys.exit(f"Stopped: {e}")
