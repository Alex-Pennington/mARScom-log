"""Offline member paper log exercise. No station or printer drivers."""
import argparse
import fcntl
import json
import os
import re
import sqlite3
import stat
import time
from datetime import datetime, timezone
from pathlib import Path

# Epson ESC 2, ESC C NUL 11, ESC O. No reset or font selection.
ALIGNMENT = object()
FORM_SETUP = bytes.fromhex("1b 32 1b 43 00 0b 1b 4f")

EVENTS = {"RX", "QUEUE", "TRY", "SENT", "LINK ACK", "QSL", "FAILED",
          "EXPIRED", "HOURLY", "STATION", "STATUS"}
DETAILS = {"ROUTINE", "GENADMIN", "COMSPOT", "NEXT HOP", "TRANSPORT",
           "RETRY LIMIT", "DEADLINE", "ON DUTY", "OFF DUTY", "-",
           "GENADMIN  BROADCAST", "EXERCISE ROUTINE", "EXERCISE QSL", "QSL",
           "TRANSPORT QSL RECEIVED", "NET CHECK-IN", "NET CHECK-OUT",
           "MODEM OK STORE OK EMCON OFF Q0"}


def valid_detail(kind, detail, stamp):
    if kind == "TRY" and re.fullmatch(
            r"(?:EXERCISE ROUTINE|ROUTINE|COMSPOT)  #[1-9][0-9]?", detail):
        return True
    if kind == "STATUS" and detail == f"NO QSL OBSERVED BY {stamp[11:16]}Z":
        return True
    return detail in DETAILS


def render(record):
    n = record["number"]
    if type(n) is not int or not 1 <= n <= 99999999:
        raise ValueError("bad event number")
    stamp = record["utc"]
    fmt = "%Y-%m-%d %H:%M:%SZ"
    if datetime.strptime(stamp, fmt).strftime(fmt) != stamp:
        raise ValueError("bad UTC")
    kind, peer, ref = record["event"], record["station"], record["ref"]
    local = kind in {"STATION", "HOURLY"} and peer == "-"
    if kind not in EVENTS or not (local or re.fullmatch("STA[0-9]{2}|NET[0-9]{2}", peer)):
        raise ValueError("bad synthetic event or station")
    if not re.fullmatch("[MG][0-9]{1,4}|-", ref):
        raise ValueError("bad reference")
    detail = record.get("detail", "-")
    if not valid_detail(kind, detail, stamp):
        raise ValueError("unknown detail code")
    line = f"{n:05} {stamp} {kind:8} {peer:5} {ref:5} {detail}"
    if len(line) > 80:
        raise ValueError("event exceeds paper width")
    return n, line


class PrinterOffline(Exception):
    """Adapter guarantees no bytes were accepted. Safe to retry."""


class SamplePages:
    """Request the fixed headings for the synthetic day."""
    def __init__(self, accept):
        self.accept = accept


def sample_pages(accept):
    return SamplePages(accept)


def run(source, state, accept, *, ready=lambda: True, wait=time.sleep):
    """Pass ALIGNMENT instead of events for a three-sheet form check."""
    alignment = source is ALIGNMENT
    sample = isinstance(accept, SamplePages)
    if sample:
        accept = accept.accept

    if alignment and sample:
        raise ValueError("alignment cannot include sample headings")

    def send(data, event=None):
        while True:
            while not ready():
                wait(1)
            if event is not None:
                with db:
                    db.execute("UPDATE position SET attempted=1")
            try:
                accept(data)
                break
            except PrinterOffline:
                if event is not None:
                    with db:
                        db.execute("UPDATE position SET attempted=0")
                wait(1)

    def emit(line, *, event=None, heading=False):
        nonlocal rows
        if not (alignment and line == "") and not re.fullmatch("[ -~]{1,80}", line):
            raise ValueError("invalid paper line")
        ending = b"\r\f" if (rows + 1) % 60 == 0 else b"\r\n"
        data = line.encode("ascii") + ending
        if event is not None:
            with db:
                db.execute("UPDATE position SET pending=?, attempted=0", (line,))
        send(data, event)
        # Record the row and its event or heading in the same transaction.
        with db:
            db.execute("UPDATE position SET rows=rows+1, headings=headings+?",
                       (int(heading),))
            if event is not None:
                db.execute("UPDATE position SET last=?, pending=NULL, attempted=0",
                           (event,))
        rows += 1

    def marker(kind, detail):
        emit(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ} {kind} {detail}")

    db = sqlite3.connect(state)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS position "
                   "(id INTEGER PRIMARY KEY CHECK(id=1), last INTEGER, pending TEXT)")
        columns = {r[1] for r in db.execute("PRAGMA table_info(position)")}
        # Older checkpoints have no physical position. Begin on a fresh form.
        for column, default in (("rows", 0), ("headings", 0), ("attempted", 1),
                                ("configured", 1), ("alignment", 0)):
            if column not in columns:
                db.execute(f"ALTER TABLE position ADD COLUMN {column} "
                           f"INTEGER NOT NULL DEFAULT {default}")
        row = db.execute("SELECT last, pending, rows, headings, attempted, configured, alignment "
                         "FROM position WHERE id=1").fetchone()
        if row is None:
            # Migrated streams default to configured to preserve their top of form.
            db.execute("INSERT INTO position(id,last,configured,alignment) "
                       "VALUES(1,0,0,?)", (alignment,))
            configured = False
            last = rows = headings = 0
        else:
            last, pending, rows, headings, attempted, configured, prior_alignment = row
            if alignment or prior_alignment:
                raise ValueError("use a fresh state for each alignment test")
        db.commit()
        if not configured:
            send(FORM_SETUP)
            with db:
                db.execute("UPDATE position SET configured=1")
        if alignment:
            for sheet in range(1, 4):
                for number in range(1, 61):
                    label = f"SHEET {sheet} LINE {number}" if number in (1, 60) else ""
                    emit(label)
            return
        if row is not None:
            marker("RESTART", f"LAST ACCEPTED {last}")
            if pending:
                number = pending.split()[0]
                if attempted:
                    marker("POSSIBLE DUPLICATE", f"EVENT {number}")
                last = int(number)
                emit(pending, event=last)
        previous = 0
        for index, raw in enumerate(source, 1):
            try:
                record = json.loads(raw)
                n = record["number"]
                if type(n) is not int or not previous < n <= 99999999:
                    raise ValueError("invalid sequence")
            except (KeyError, TypeError, ValueError, RecursionError):
                # Never invent an event number or advance past unknown data.
                marker("UNREADABLE EVENT", f"INPUT LINE {index}")
                continue
            previous = n
            if n <= last:
                continue
            try:
                _, line = render(record)
            except (KeyError, TypeError, ValueError):
                # Keep the leading number for pending-line crash recovery.
                line = f"{n:05} UNREADABLE EVENT {n:05}"
            if n > last + 1:
                marker("GAP", f"EVENTS {last+1}-{n-1} UNAVAILABLE")
            if sample and n in (1, 59):
                page = 1 if n == 1 else 2
                titles = (f"mARScom   MEMBER STA12   31 DEC 2026 UTC   SYNTHETIC SAMPLE"
                          f"        PAGE {page} OF 2",
                          "LINE  UTC DATE   TIME      EVENT    PEER  REF   DETAIL")
                for i, title in enumerate(titles, 2 * (page - 1)):
                    if headings <= i:
                        emit(title, heading=True)
                        headings = i + 1
            emit(line, event=n)
            last = n
    finally:
        db.close()


def simulate(source, directory, *, sample=False, wait=time.sleep):
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        def accept(data):
            try:
                fd = open_paper()
            except FileNotFoundError as exc:
                raise PrinterOffline from exc
            with os.fdopen(fd, "ab", buffering=0) as paper:
                if paper.write(data) != len(data):
                    raise OSError("short write")
                os.fsync(fd)

        def open_paper():
            # Reopen for every line so removing the file simulates an outage.
            path = directory / "paper.txt"
            if not stat.S_ISREG(path.lstat().st_mode):
                raise OSError("expected a regular simulation file")
            return os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)

        run(source, directory / "position.db",
            sample_pages(accept) if sample else accept, wait=wait)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path, nargs="?")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sample", action="store_true", help="add day.jsonl headings")
    parser.add_argument("--alignment", action="store_true", help="mark rows 1 and 60 on three forms")
    args = parser.parse_args()
    if args.alignment and (args.events or args.sample):
        parser.error("--alignment takes only a fresh directory")
    if not args.alignment and not args.events:
        parser.error("provide an events file or --alignment")
    try:
        if args.alignment:
            simulate(ALIGNMENT, args.directory)
        else:
            with args.events.open("rb") as source:
                simulate(source, args.directory, sample=args.sample)
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
        parser.exit(1, "Check synthetic input, state and paper.txt, then rerun.\n")
