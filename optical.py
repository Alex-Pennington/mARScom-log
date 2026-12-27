"""ISO transport. Only write_session can issue an optical write."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from journal import HEADER, LIMIT, WIDTH, require

DEVICE = re.compile(r"/dev/sr[0-9]+")
NAME = re.compile(r"B[0-9]{7}\.MAR")
LABEL = "MARSCDR1"


def real(path):
    return DEVICE.fullmatch(str(path)) is not None


def address(path):
    if real(path):
        require(path.is_block_device(), "No optical block device at " + str(path))
        return str(path)
    require(
        path.suffix == ".iso" and not path.is_symlink() and (not path.exists() or path.is_file()),
        "Use a regular .iso file or /dev/srN",
    )
    return "stdio:" + str(path.absolute())


def xor(*args):
    cmd = ["xorriso", "-no_rc", "-abort_on", "FAILURE", "-return_with", "SORRY", "32", *args]
    res = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=dict(os.environ, LC_ALL="C"),
    )
    if res.returncode:
        raise ValueError(
            "xorriso failed. Check media before retry. "
            + res.stderr.decode(errors="replace")[-1000:]
        )
    return res.stdout.decode("utf8", errors="replace")


def inventory(path, session=None):
    require(path.exists(), "Media path missing")
    select = ["-load", "session", str(session)] if session else []
    out = xor(
        "-indev",
        address(path),
        *select,
        "-pvd_info",
        "-ls",
        "/",
        "--",
        "-find",
        "/",
        "-exec",
        "report_lba",
        "--",
        "-end",
    )
    require(
        re.search(r"^Volume Id +: " + LABEL + r"\s*$", out, re.MULTILINE), "Unexpected volume label"
    )
    names = re.findall(r"^'([^'\n]+)'$", out, re.MULTILINE)
    require(
        0 < len(names) <= 99 and all(NAME.fullmatch(n) for n in names), "Unexpected ISO directory"
    )
    items = {}
    for line in out.splitlines():
        if line.startswith("File data lba:"):
            parts = [p.strip() for p in line[14:].split(",")]
            require(len(parts) == 5 and parts[0] == "0", "Unexpected file extent")
            name = parts[-1].strip("'").lstrip("/")
            start, blocks, length = map(int, parts[1:4])
            require(
                start >= 0
                and HEADER <= length <= HEADER + WIDTH * LIMIT
                and blocks == (length + 2047) // 2048
                and name not in items,
                "Invalid extent",
            )
            items[name] = (start, length)
    require(sorted(names) == sorted(items), "Directory and extents disagree")
    return dict(sorted(items.items()))


def read_blob(path, extent):
    start, length = extent
    with path.open("rb", buffering=0) as f:
        f.seek(2048 * start)
        data = bytearray()
        while len(data) < length:
            block = f.read(min(1024 * 1024, length - len(data)))
            if not block:
                break
            data.extend(block)
    require(len(data) == length, "Short read at LBA " + str(start))
    return bytes(data)


def check_drive(path, blank, needed):
    import marsprobe

    fd = os.open(address(path), os.O_RDONLY | os.O_NONBLOCK)
    try:
        current, profiles, _ = marsprobe.parse(marsprobe.config(fd))
    finally:
        os.close(fd)
    require(current == 9 and 9 in profiles, "Inserted media must report CD-R")
    toc = xor("-indev", address(path), "-toc", "-end")
    status = re.search(r"^Media status\s*:\s*(.+)$", toc, re.MULTILINE)
    free = re.search(r"(\d+) writable", toc)
    require(
        status and ("is blank" if blank else "is appendable") in status[1],
        "Unexpected disc state. Check xorriso -indev DEVICE -toc",
    )
    require(free and int(free[1]) >= needed, "Cannot confirm enough free writable sectors")


def write_session(path, name, blob, old, needed, burn=False):
    # Stage the candidate ISO alongside the original. Never edit an image in place.
    target = address(path)
    physical = real(path)
    require(physical == burn, "Use --burn only with an explicit /dev/srN CD-R target")
    with tempfile.TemporaryDirectory(dir=None if physical else path.parent) as tmp:
        source = Path(tmp) / name
        source.write_bytes(blob)
        if physical:
            check_drive(path, not old, needed)
            dest = path
        else:
            dest = Path(tmp) / "candidate.iso"
            if old:
                shutil.copyfile(path, dest)
            target = address(dest)
        xor(
            "-dev",
            target,
            "-volid",
            LABEL,
            "-overwrite",
            "off",
            "-map",
            str(source.absolute()),
            "/" + name,
            "-close",
            "off",
            "-end",
        )
        items = inventory(dest)
        require(
            set(items) == set(old) | {name} and all(items[k] == v for k, v in old.items()),
            "Previous extents changed or directory mismatch",
        )
        require(read_blob(dest, items[name]) == blob, "New batch readback differs")
        if not physical:
            with dest.open("rb") as file:
                os.fsync(file.fileno())
            os.replace(dest, path)
            fd = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
