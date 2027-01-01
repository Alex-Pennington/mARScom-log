"""Offline member paper log exercise. No station or printer drivers."""
import argparse
import fcntl
import json
import os
import re
import sqlite3
import stat
from datetime import datetime, timezone
from pathlib import Path

EVENTS = {"RX", "QUEUE", "TRY", "SENT", "LINK ACK", "QSL", "FAILED",
          "EXPIRED", "HOURLY", "STATION"}
DETAILS = {"ROUTINE", "GENADMIN", "COMSPOT", "NEXT HOP", "TRANSPORT",
           "RETRY LIMIT", "DEADLINE", "ON DUTY", "OFF DUTY", "-"}


def render(record):
    n = record["number"]
    if type(n) is not int or not 1 <= n <= 99999999:
        raise ValueError("bad event number")
    stamp = record["utc"]
    fmt = "%Y-%m-%d %H:%M:%SZ"
    if datetime.strptime(stamp, fmt).strftime(fmt) != stamp:
        raise ValueError("bad UTC")
    kind, peer, ref = record["event"], record["station"], record["ref"]
    if kind not in EVENTS or not re.fullmatch("STA[0-9]{2}|NET[0-9]{2}", peer):
        raise ValueError("bad synthetic event or station")
    if not re.fullmatch("[MG][0-9]{1,4}|-", ref):
        raise ValueError("bad reference")
    detail = record.get("detail", "-")
    if detail not in DETAILS:
        raise ValueError("unknown detail code")
    return n, f"{n:05} {stamp} {kind:8} {peer:5} {ref:5} {detail}"


def run(source, state, accept):
    def emit(line):
        if not re.fullmatch("[ -~]{1,80}", line):
            raise ValueError("invalid paper line")
        accept((line + "\r\n").encode("ascii"))

    def marker(kind, detail):
        emit(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ} {kind} {detail}")

    db = sqlite3.connect(state)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS position "
                   "(id INTEGER PRIMARY KEY CHECK(id=1), last INTEGER, pending TEXT)")
        row = db.execute("SELECT last, pending FROM position WHERE id=1").fetchone()
        if row is None:
            db.execute("INSERT INTO position VALUES(1,0,NULL)")
            last = 0
        else:
            last, pending = row
            marker("RESTART", f"LAST ACCEPTED {last}")
            if pending:
                marker("POSSIBLE DUPLICATE", f"EVENT {pending.split()[0]}")
                emit(pending)
                last = int(pending.split()[0])
                db.execute("UPDATE position SET last=?, pending=NULL", (last,))
        db.commit()
        previous = 0
        for raw in source:
            n, line = render(json.loads(raw))
            if n <= previous:
                raise ValueError("events must be strictly increasing")
            previous = n
            if n <= last:
                continue
            if n > last + 1:
                marker("GAP", f"EVENTS {last+1}-{n-1} UNAVAILABLE")
            with db:
                db.execute("UPDATE position SET pending=?", (line,))
            emit(line)
            with db:
                db.execute("UPDATE position SET last=?, pending=NULL", (n,))
            last = n
    finally:
        db.close()


def simulate(source, directory):
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def accept(data):
            # Reopen for every line so removing the file simulates an outage.
            path = directory / "paper.txt"
            if not stat.S_ISREG(path.lstat().st_mode):
                raise OSError("expected a regular simulation file")
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
            with os.fdopen(fd, "ab", buffering=0) as paper:
                if paper.write(data) != len(data):
                    raise OSError("short write")
                os.fsync(fd)

        run(source, directory / "position.db", accept)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        with args.events.open(encoding="utf8") as source:
            simulate(source, args.directory)
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
        parser.exit(1, "Check synthetic input, state and paper.txt, then rerun.\n")
