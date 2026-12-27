#!/usr/bin/env python3
"""mARScom CD-R laboratory logger and recovery tools."""

import argparse
import fcntl
import json
import os
import sqlite3
import sys
import uuid
from datetime import timezone
from pathlib import Path

import journal as j
import optical as opt
import packet
from journal import require


def db(path):
    c = sqlite3.connect(path, timeout=15)
    c.execute("pragma synchronous=FULL")
    c.execute("pragma journal_mode=WAL")
    return c


def spool(path):
    c = db(path)
    with c:
        c.execute("create table if not exists identity(id integer primary key, stream text)")
        c.execute("insert or ignore into identity values(1,?)", (uuid.uuid4().hex,))
        c.execute(
            "create table if not exists queue(seq integer primary key, stamp text, line blob)"
        )
        c.execute(
            "create table if not exists ledger(batch integer primary key, volume int, last int, digest text, sectors int)"
        )
    return c


def enqueue(c, source, echo=False):
    # Each row is committed independently before it can be echoed to the printer.
    for line in source:
        require(line.endswith(b"\n") and len(line) <= 82, "Incomplete or oversized input row")
        text = line[:-1]
        if text.endswith(b"\r"):
            text = text[:-1]
        stamp = j.utc()
        j.fields(1, stamp, text)
        with c:
            seq = c.execute("insert into queue(stamp,line) values(?,?)", (stamp, text)).lastrowid
        if echo:
            sys.stdout.buffer.write(text.ljust(80) + b"\r\n")
            sys.stdout.buffer.flush()
        yield seq


def state(c):
    stream = c.execute("select stream from identity").fetchone()[0]
    batch, volume, last, digest = c.execute(
        "select batch,volume,last,digest from ledger order by batch desc limit 1"
    ).fetchone() or (0, 0, 0, j.ZERO)
    high = c.execute("select coalesce(max(seq),0) from queue").fetchone()[0]
    used = c.execute(
        "select coalesce(sum(sectors),0) from ledger where volume=?", (volume,)
    ).fetchone()[0]
    return dict(
        stream=stream,
        batch=batch,
        volume=volume,
        committed=last,
        digest=digest,
        queued=high - last,
        estimated_free_sectors=j.CAPACITY - used,
    )


def planned(c, s, volume, count):
    rows = c.execute(
        "select seq,stamp,line from queue where seq>? order by seq limit ?", (s["committed"], count)
    )
    payload = b"".join(j.fields(*r) for r in rows)
    require(len(payload) == count * j.WIDTH, "Missing spool rows")
    return j.build(s["stream"], volume, s["batch"] + 1, s["committed"] + 1, s["digest"], payload)


def media(path):
    return packet if path.suffix == ".pkt" else opt


def price(path):
    return packet.cost if media(path) is packet else j.cost


def remember(c, s, volume, count, blob, cost):
    with c:
        c.execute(
            "insert into ledger values(?,?,?,?,?)",
            (
                s["batch"] + 1,
                volume,
                s["committed"] + count,
                j.sha(blob),
                cost(count, volume != s["volume"]),
            ),
        )


def commit(c, path, limit=j.LIMIT, next_disc=False, burn=False, expected_batch=None):
    """Serialize commits, but allow new input during optical I/O."""
    require(1 <= limit <= j.LIMIT, "Batch limit out of range")
    require(opt.real(path) == burn, "A device requires --burn. Use a file for simulation.")
    backend = media(path)
    backend.address(path)
    cost = price(path)
    lock = c.execute("pragma database_list").fetchone()[2] + ".commit.lock"
    with open(lock, "a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        s = state(c)
        require(
            expected_batch is None or expected_batch == s["batch"], "Recorder advanced concurrently"
        )
        require(s["queued"] > 0, "No pending rows")
        require(not next_disc or s["volume"] > 0, "Start the first disc without --next-disc")
        vol = s["volume"] + 1 if next_disc or not s["volume"] else s["volume"]
        # Validate the previous packet and possible unreceipted tail in constant
        # media reads. A separate full verification checks the entire chain.
        start = 0
        if backend is packet:
            expected = {}
            if vol == s["volume"]:
                sectors = c.execute(
                    "select sectors from ledger where batch=?", (s["batch"],)
                ).fetchone()[0]
                used = j.CAPACITY - s["estimated_free_sectors"]
                start = 0 if sectors == used else used - packet.RESERVE - sectors
                expected[j.filename(s["batch"])] = s["digest"]
        else:
            expected = {
                j.filename(b): d
                for b, d in c.execute("select batch,digest from ledger where volume=?", (vol,))
            }
        items = {}
        if burn:
            # Blank physical media have no ISO directory. A previously written
            # first session can be reconciled using the same spool and target.
            toc = opt.xor("-indev", opt.address(path), "-toc", "-end")
            exists = "is blank" not in toc
        else:
            exists = path.exists()
        if exists:
            items = (
                packet.inventory(path, start=start) if backend is packet else opt.inventory(path)
            )
        name = j.filename(s["batch"] + 1)
        require(
            set(items) in (set(expected), set(expected) | {name}), "Wrong disc or stale directory"
        )
        for k, digest in expected.items():
            require(
                j.sha(opt.read_blob(path, items[k])) == digest,
                "Earlier batch damaged or wrong disc: " + k,
            )
        if name in items:
            blob = opt.read_blob(path, items[name])
            n = j.parse(blob)["count"]
            require(
                n <= s["queued"] and blob == planned(c, s, vol, n), "Unrecognized uncommitted batch"
            )
            remember(c, s, vol, n, blob, cost)
            return "Reconciled " + name + " without rewriting"
        first = not expected
        free = j.CAPACITY if first else s["estimated_free_sectors"]
        max_rows = (free - cost(1, first) + 1) * 16 - j.HEADER // j.WIDTH
        count = min(limit, s["queued"], max_rows)
        require(
            count > 0 and (backend is packet or len(expected) < 99),
            "Model full. Use fresh media and --next-disc",
        )
        blob = planned(c, s, vol, count)
        backend.write_session(path, name, blob, items, cost(count, first), burn)
        remember(c, s, vol, count, blob, cost)
        return "Readback OK " + name + " rows=" + str(count)


def batches(paths, session=None):
    require(
        not session or (session > 0 and len(paths) == 1), "Select one disc for a historical session"
    )
    prior = None
    for volume, path in enumerate(paths, 1):
        items = media(path).inventory(path, session)
        for name, extent in items.items():
            try:
                data = opt.read_blob(path, extent)
                meta = j.parse(data)
                require(
                    meta["volume"] == volume and name == j.filename(meta["batch"]),
                    "Wrong volume or filename",
                )
                j.follows(prior, meta)
                for _ in j.records(meta, data):
                    pass
                prior = meta
                yield meta, data
            except (ValueError, OSError) as exc:
                raise ValueError(f"{name}: {exc}") from exc


def process(paths, session=None, output=None, replay=None, expected_tip=None):
    """Verify everything before publishing a normal export or committing replay."""
    c = db(replay) if replay else None
    count = added = 0
    last = None
    try:
        if c:
            c.execute("begin immediate")
            c.execute(
                "create table if not exists history(stream text, seq integer, stamp text, line blob, primary key(stream,seq))"
            )
        for meta, data in batches(paths, session):
            if output or c:
                for seq, stamp, text in j.records(meta, data):
                    if output:
                        output.write(text + b"\n")
                    if c:
                        row = (meta["stream"], seq, stamp, text)
                        if c.execute("insert or ignore into history values(?,?,?,?)", row).rowcount:
                            added += 1
                        else:
                            require(
                                c.execute(
                                    "select stamp,line from history where stream=? and seq=?",
                                    row[:2],
                                ).fetchone()
                                == row[2:],
                                "Replay conflict at " + str(seq),
                            )
            last = meta
            count += meta["count"]
        require(last is not None, "No batches")
        if expected_tip is not None:
            require(
                last["digest"] == expected_tip,
                "Expected tip differs. Check for missing final sessions",
            )
        if c:
            c.commit()
        return dict(
            rows=count,
            batches=last["batch"],
            stream=last["stream"],
            digest=last["digest"],
            inserted=added,
        )
    finally:
        if c:
            c.close()


def resume(paths, target, expected_tip):
    """Rebuild a fresh queue and receipt ledger without sending messages."""
    import tempfile

    require(not target.exists(), "Choose a new spool path")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staging = Path(tmp) / "resume.db"
        c = spool(staging)
        try:
            with c:
                previous_volume = 0
                for meta, data in batches(paths):
                    if not previous_volume:
                        c.execute("update identity set stream=?", (meta["stream"],))
                    c.executemany(
                        "insert into queue(seq,stamp,line) values(?,?,?)", j.records(meta, data)
                    )
                    c.execute(
                        "insert into ledger values(?,?,?,?,?)",
                        (
                            meta["batch"],
                            meta["volume"],
                            meta["first"] + meta["count"] - 1,
                            meta["digest"],
                            price(paths[meta["volume"] - 1])(
                                meta["count"], meta["volume"] != previous_volume
                            ),
                        ),
                    )
                    previous_volume = meta["volume"]
                result = state(c)
                require(
                    result["committed"] and result["digest"] == expected_tip,
                    "Missing or incorrect final receipt",
                )
            require(
                c.execute("pragma wal_checkpoint(truncate)").fetchone()[0] == 0, "Checkpoint failed"
            )
        finally:
            c.close()
        os.link(staging, target)
        return result


def watch(c, image, limit, seconds):
    """A separate virtual recorder lets the intake process stay responsive."""
    import time
    from datetime import datetime

    require(
        1 <= limit <= j.LIMIT and seconds > 0 and not opt.real(image),
        "Invalid image, count or timeout",
    )
    opt.address(image)
    while True:
        s = state(c)
        if s["queued"]:
            stamp = c.execute(
                "select stamp from queue where seq=?", (s["committed"] + 1,)
            ).fetchone()[0]
            oldest = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if s["queued"] >= limit or time.time() - oldest.timestamp() >= seconds:
                print(commit(c, image, limit), file=sys.stderr, flush=True)
                continue
        time.sleep(0.5)


def simulate(n):
    for i in range(n):
        yield (
            "%012d " % (i + 1)
            + ("RX TEST", "TX LOG ONLY", "ION SFI=142 K=3", "SEI X=0.002 Y=0.004", "SYS CHECK")[
                i % 5
            ]
            + "\n"
        ).encode()


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    def command(name, desc):
        return sub.add_parser(name, help=desc, description=desc)

    command("simulate", "Generate synthetic printable rows").add_argument("count", type=int)
    for name, desc in [
        ("log", "Capture stdin and optionally echo padded rows to stdout"),
        ("commit", "Commit the next queued batch to an image or explicitly selected CD-R"),
        ("status", "Inspect spool and estimated remaining capacity"),
    ]:
        q = command(name, desc)
        q.add_argument("spool", type=Path)
        if name == "log":
            q.add_argument("--echo", action="store_true")
            q.add_argument("--image", type=Path, help="Auto-commit to a file at --every rows")
            q.add_argument("--every", type=int, default=10000)
        if name == "commit":
            q.add_argument("target", type=Path)
            q.add_argument("--limit", type=int, default=j.LIMIT)
            q.add_argument(
                "--burn",
                action="store_true",
                help="Authorize an irreversible CD-R session on /dev/srN",
            )
            q.add_argument(
                "--next-disc", action="store_true", help="Continue sequence on a fresh disc"
            )
    for name, desc in [
        ("verify", "Verify complete volume chain"),
        ("recover", "Export 80-column lines to stdout"),
        ("replay", "Merge history into an isolated SQLite database, with no transmissions"),
        ("salvage", "Export verified prefix only. Exit nonzero on damage"),
    ]:
        q = command(name, desc)
        if name == "replay":
            q.add_argument("history", type=Path)
        q.add_argument("media", nargs="+", type=Path)
        q.add_argument("--session", type=int, help="Select a historical session on disc 1")
        q.add_argument("--tip", help="Require a known last batch SHA-256 digest")
    q = command("resume", "Rebuild a new capture spool from complete verified media")
    q.add_argument("spool", type=Path)
    q.add_argument("media", nargs="+", type=Path)
    q.add_argument("--tip", required=True)
    q = command("watch", "Run a separate count or age based image recorder")
    q.add_argument("spool", type=Path)
    q.add_argument("image", type=Path)
    q.add_argument("--every", type=int, default=10000)
    q.add_argument("--seconds", type=int, default=3600)
    command("toc", "Inspect media, sessions and free space").add_argument("target", type=Path)
    command("probe", "Read optical drive capabilities")
    return p


def main():
    import tempfile

    os.umask(0o077)
    args = parser().parse_args()
    cmd = args.command
    if cmd == "resume":
        print(json.dumps(resume(args.media, args.spool, args.tip)))
        return 0
    if cmd == "watch":
        require(args.spool.is_file(), "Start capture first")
        return watch(spool(args.spool), args.image, args.every, args.seconds)
    if cmd == "probe":
        import marsprobe

        return marsprobe.main()
    if cmd == "toc":
        require(args.target.exists(), "Missing media")
        print(opt.xor("-indev", opt.address(args.target), "-toc", "-end"))
        return 0
    if cmd == "simulate":
        require(args.count > 0, "Use a positive count")
        sys.stdout.buffer.writelines(simulate(args.count))
        return 0
    if cmd in ("commit", "status", "log"):
        if cmd != "log":
            require(args.spool.is_file(), "Spool not found")
        c = spool(args.spool)
        if cmd == "commit":
            print(commit(c, args.target, args.limit, args.next_disc, args.burn), file=sys.stderr)
        elif cmd == "log":
            if args.image:
                require(
                    not opt.real(args.image) and 1 <= args.every <= j.LIMIT,
                    "Use an ISO and a valid batch interval",
                )
                opt.address(args.image)
                while state(c)["queued"] >= args.every:
                    print(commit(c, args.image, args.every), file=sys.stderr)
            for seq in enqueue(c, iter(lambda: sys.stdin.buffer.readline(83), b""), args.echo):
                if args.image and state(c)["queued"] >= args.every:
                    print(commit(c, args.image, args.every), file=sys.stderr)
            print(json.dumps(state(c)), file=sys.stderr)
            return 0
        print(json.dumps(state(c)))
        return 0
    if cmd == "recover":
        with tempfile.TemporaryFile() as temp:
            result = process(args.media, args.session, output=temp, expected_tip=args.tip)
            temp.seek(0)
            import shutil

            shutil.copyfileobj(temp, sys.stdout.buffer)
    else:
        result = process(
            args.media,
            args.session,
            sys.stdout.buffer if cmd == "salvage" else None,
            getattr(args, "history", None),
            args.tip,
        )
    print(json.dumps(result), file=sys.stderr if cmd in ("recover", "salvage") else sys.stdout)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, sqlite3.Error) as exc:
        print("Stopped:", exc, file=sys.stderr)
        sys.exit(1)
