"""Sparse CD-R packet simulation. No device I/O or ISO filesystem."""

import json
import os

import journal as j
from journal import require

SECTOR = 2048
GAP = 7
RESERVE = 11400


def cost(rows, first):
    return (RESERVE if first else 0) + GAP + (j.HEADER + rows * j.WIDTH + SECTOR - 1) // SECTOR


def address(path):
    require(
        path.suffix == ".pkt" and not path.is_symlink() and (not path.exists() or path.is_file()),
        "Expected a regular .pkt model",
    )


def inventory(path, session=None, start=0):
    address(path)
    require(session is None, "Packet models have no ISO sessions")
    items = {}
    size = path.stat().st_size
    require(0 < size <= j.CAPACITY * SECTOR, "Invalid model size")
    with path.open("rb") as f:
        while True:
            f.seek(start * SECTOR)
            raw = f.read(j.HEADER)
            require(raw.startswith(j.MAGIC), "Bad packet header")
            meta = json.loads(raw[len(j.MAGIC) :].decode("ascii"))
            require(
                isinstance(meta, dict)
                and type(meta.get("batch")) is int
                and type(meta.get("count")) is int
                and 1 <= meta["count"] <= j.LIMIT,
                "Bad packet length",
            )
            name = j.filename(meta["batch"])
            require(name not in items, "Duplicate packet")
            length = j.HEADER + meta["count"] * j.WIDTH
            items[name] = (start, length)
            end = start + (length + SECTOR - 1) // SECTOR
            require(end * SECTOR <= size, "Truncated model")
            if end * SECTOR == size:
                return items
            start = end + GAP


def write_session(path, name, blob, old, needed, burn=False):
    address(path)
    require(not burn and name not in old, "Model write only")
    start = 0
    if old:
        lba, length = list(old.values())[-1]
        start = lba + (length + SECTOR - 1) // SECTOR + GAP
    raw = blob.ljust((len(blob) + SECTOR - 1) // SECTOR * SECTOR, b"\0")
    require(start + len(raw) // SECTOR + GAP + RESERVE <= j.CAPACITY, "Packet budget exceeded")
    with path.open("r+b" if old else "x+b", buffering=0) as f:
        require(f.seek(0, 2) == max(0, start - GAP) * SECTOR, "Unexpected end of model")
        f.seek(start * SECTOR)
        require(f.write(raw) == len(raw), "Short packet write")
        os.fsync(f.fileno())
        f.seek(start * SECTOR)
        require(f.read(len(raw)) == raw, "Packet readback failed")
    if not old:
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
