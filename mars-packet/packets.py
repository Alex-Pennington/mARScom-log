#!/usr/bin/env python3
"""mARScom packet-mode CD-R experiment. File commands never open optical devices."""

import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import uuid
import time

import journal as j
from journal import require

SECTOR = 2048
LINK = 7
BUDGET = j.CAPACITY - 11400
WIDTHS = (1, 2, 4, 8, 16, 32)


def capacity(width):
    return BUDGET // (width + LINK)


def lines(src):
    for raw in iter(lambda: src.readline(83), b""):
        require(raw.endswith(b"\n"), "Missing line ending or row too long")
        text = raw[:-1]
        if text.endswith(b"\r"):
            text = text[:-1]
        stamp = j.utc()
        j.fields(1, stamp, text)
        yield stamp, text


def groups(rows, size):
    ready = []
    for row in rows:
        ready.append(row)
        if len(ready) == size:
            yield ready
            ready = []
    if ready:
        yield ready


def unpack(raw):
    require(len(raw) >= SECTOR and len(raw) % SECTOR == 0, "Short packet")
    # Find the end by stripping only NUL fill. Payload always ends in LF.
    blob = raw.rstrip(b"\0")
    meta = j.parse(blob)
    require(meta["count"] <= 12 and meta["volume"] == 1, "Unexpected packet format")
    rows = list(j.records(meta, blob))
    return meta, rows


def send(drive, rows, stream, previous, width):
    """One WRITE(10), one blocking sync, one fresh track query and one readback."""
    start = time.monotonic()
    n = previous["batch"] + 1 if previous else 1
    first = previous["first"] + previous["count"] if previous else 1
    prev = previous["digest"] if previous else j.ZERO
    payload = b"".join(j.fields(first + i, *r) for i, r in enumerate(rows))
    require(1 <= len(rows) <= 12 and width in WIDTHS, "Bad payload or write size")
    blob = j.build(stream, 1, n, first, prev, payload)
    raw = blob.ljust(width * SECTOR, b"\0")
    pos, free = drive.position()
    require(pos == (n - 1) * (width + LINK), "Address changed unexpectedly before write")
    require(free >= width + LINK, "Insufficient writable sectors")
    drive.write(pos, raw)
    drive.sync()
    after, _ = drive.position()
    require(
        after == pos + width + LINK,
        f"Unexpected next writable address {after} after LBA {pos}. Stop and inspect.",
    )
    read = drive.read(pos, width)
    require(read == raw, "Readback differs. Stop and inspect.")
    meta, _ = unpack(read)
    j.follows(previous, meta)
    receipt = dict(
        packet=n,
        first=first,
        count=len(rows),
        lba=pos,
        after=after,
        width=width,
        stream=stream,
        digest=meta["digest"],
        elapsed_ms=round((time.monotonic() - start) * 1000, 3),
    )
    return meta, receipt


class Model:
    """Sparse sector view. Link sectors are holes, never payload or drive commands."""

    def __init__(self, fd, width, limit=BUDGET):
        self.fd = fd
        self.width = width
        self.limit = limit
        self.cursor = 0
        self.pending = False

    def position(self):
        require(not self.pending, "No new address before sync")
        return self.cursor, self.limit - self.cursor

    def write(self, pos, raw):
        require(
            not self.pending and pos == self.cursor and len(raw) == SECTOR * self.width, "Bad write"
        )
        require(os.pwrite(self.fd, raw, pos * SECTOR) == len(raw), "Short write")
        self.pending = True

    def sync(self):
        require(self.pending, "No pending data")
        os.fsync(self.fd)
        self.cursor += self.width + LINK
        self.pending = False

    def read(self, pos, width):
        return os.pread(self.fd, width * SECTOR, pos * SECTOR)


def scan(reader, width, first, count, output=None, tip=None):
    require(width in WIDTHS and first >= 0 and count > 0, "Invalid packet geometry")
    last = None
    for index in range(count):
        pos = first + index * (width + LINK)
        try:
            raw = reader.read(pos, width)
            require(len(raw) == SECTOR * width, "Short packet")
            meta, rows = unpack(raw)
            j.follows(last, meta)
            if output is not None:
                output.write(b"".join(row[2] + b"\n" for row in rows))
            last = meta
        except (OSError, ValueError) as exc:
            raise ValueError(f"Packet {index + 1} at LBA {pos}: {exc}") from exc
    if tip is not None:
        require(last["digest"] == tip, "Receipt mismatch or missing tail")
    return last


def summary(last):
    return dict(
        packets=last["batch"],
        rows=last["first"] + last["count"] - 1,
        stream=last["stream"],
        digest=last["digest"],
    )


def inspect_model(model, out=None, tip=None):
    size = os.fstat(model.fd).st_size
    span = (model.width + LINK) * SECTOR
    count = (size + span - 1) // span
    require(0 < size <= model.limit * SECTOR, "Empty or oversized model")
    last = scan(model, model.width, 0, count, out, tip)
    require(size == (count - 1) * span + model.width * SECTOR, "Trailing bytes or incomplete gap")
    model.cursor = count * (model.width + LINK)
    return last


def record(drive, batches, width, previous=None, receipts=None):
    stream = previous["stream"] if previous else uuid.uuid4().hex
    for rows in batches:
        previous, receipt = send(drive, rows, stream, previous, width)
        if receipts:
            print(json.dumps(receipt), file=receipts, flush=True)
    require(previous is not None, "No records supplied")
    return previous


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("capacity")
    for name in ("create", "append", "verify", "recover", "salvage"):
        p = commands.add_parser(name)
        p.add_argument("model", type=Path)
        p.add_argument("--width", type=int, choices=WIDTHS, default=1)
        if name != "create":
            p.add_argument("--tip", required=name == "append")
        if name in ("create", "append"):
            p.add_argument("--rows", type=int, choices=range(1, 13), default=1)
            p.add_argument(
                "--receipts",
                action="store_true",
                help="Print one JSON receipt per successful readback",
            )
    a = parser.parse_args()
    if a.command == "capacity":
        for w in WIDTHS:
            print(
                f"{w:2d} payload sectors   {capacity(w):6d} packets   {12 * capacity(w):7d} rows if packed 12 per packet"
            )
        return
    path = a.model
    writing = a.command in ("create", "append")
    require(path.suffix == ".pkt" and not path.is_symlink(), "Choose a regular .pkt file")
    require(a.command == "create" or path.is_file(), "Expected an existing regular .pkt file")
    import fcntl

    with path.open(
        "x+b" if a.command == "create" else ("r+b" if writing else "rb"), buffering=0
    ) as f:
        require(stat.S_ISREG(os.fstat(f.fileno()).st_mode), "Regular files only")
        fcntl.flock(f, (fcntl.LOCK_EX if writing else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        d = Model(f.fileno(), a.width)
        if writing:
            previous = inspect_model(d, tip=a.tip) if a.command == "append" else None
            last = record(
                d,
                groups(lines(sys.stdin.buffer), a.rows),
                a.width,
                previous,
                sys.stderr if a.receipts else None,
            )
        elif a.command == "recover":
            import shutil

            with tempfile.TemporaryFile() as buf:
                last = inspect_model(d, buf, a.tip)
                buf.seek(0)
                shutil.copyfileobj(buf, sys.stdout.buffer)
        else:
            last = inspect_model(d, sys.stdout.buffer if a.command == "salvage" else None, a.tip)
        print(
            json.dumps(summary(last)),
            file=sys.stderr if a.command in ("recover", "salvage") else sys.stdout,
        )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"Stopped: {exc}")
