#!/usr/bin/env python3
"""mARScom Linux optical inventory. Read-only. Python 3.6+ standard library."""

import ctypes as C
import os
import re
import sys
from pathlib import Path


class SG(C.Structure):
    # Linux <scsi/sg.h> sg_io_hdr_t, native ABI.
    _fields_ = [
        (name, typ)
        for typ, names in (
            (C.c_int, "interface direction"),
            (C.c_ubyte, "cmdlen senselen"),
            (C.c_ushort, "iovecs"),
            (C.c_uint, "length"),
            (C.c_void_p, "data command sense"),
            (C.c_uint, "timeout flags"),
            (C.c_int, "pack"),
            (C.c_void_p, "usr"),
            (C.c_ubyte, "status masked msg actualsense"),
            (C.c_ushort, "host driver"),
            (C.c_int, "resid"),
            (C.c_uint, "duration info"),
        )
        for name in names.split()
    ]


def config(fd):
    # MMC GET CONFIGURATION, RT=0 returns all features even without media.
    cmd = C.create_string_buffer(bytes.fromhex("46 00 00 00 00 00 00 10 00 00"), 10)
    data, sense = C.create_string_buffer(4096), C.create_string_buffer(64)
    h = SG(
        ord("S"),
        -3,
        10,
        64,
        0,
        4096,
        C.addressof(data),
        C.addressof(cmd),
        C.addressof(sense),
        10000,
    )
    ioctl = C.CDLL(None, use_errno=True).ioctl
    ioctl.argtypes = (C.c_int, C.c_ulong, C.c_void_p)
    if ioctl(fd, 0x2285, C.byref(h)) < 0:
        raise OSError(C.get_errno(), os.strerror(C.get_errno()))
    if h.info & 1 or h.status or h.host or h.driver or not 0 <= h.resid <= 4096:
        raise ValueError("MMC request failed, sense " + sense.raw[: h.actualsense].hex())
    return data.raw[: 4096 - h.resid]


def parse(b):
    def num(x):
        return int.from_bytes(x, "big")

    end = num(b[:4]) + 4
    if not 8 <= end <= len(b):
        raise ValueError("incomplete configuration")
    f = {}
    i = 8
    while i < end:
        if i + 4 > end or i + 4 + b[i + 3] > end:
            raise ValueError("short feature descriptor")
        n = i + 4 + b[i + 3]
        f[num(b[i : i + 2])] = b[i + 4 : n]
        i = n
    p = f.get(0, b"")
    if len(p) % 4:
        raise ValueError("short profile list")
    return num(b[6:8]), [num(p[j : j + 2]) for j in range(0, len(p), 4)], f


def describe(b):
    current, profiles, features = parse(b)
    names = {
        8: "CD-ROM",
        9: "CD-R",
        10: "CD-RW",
        16: "DVD-ROM",
        17: "DVD-R",
        18: "DVD-RAM",
        19: "DVD-RW RO",
        20: "DVD-RW sequential",
        26: "DVD+RW",
        27: "DVD+R",
        43: "DVD+R DL",
        64: "BD-ROM",
        65: "BD-R",
        67: "BD-RE",
    }
    print("Profiles:", ", ".join(names.get(i, hex(i)) for i in profiles) or "unreported")
    print("Current medium:", names.get(current, hex(current) if current else "none/unknown"))
    print("CD-R profile:", "yes" if 9 in profiles else "unreported")
    print("CD track-at-once feature:", "yes" if 0x2D in features else "unreported")
    print("CD session-at-once feature:", "yes" if 0x2E in features else "unreported")
    plus = features.get(0x2A)
    print("DVD+RW write flag:", ("yes" if plus[0] & 1 else "no") if plus else "unreported")
    if 26 in profiles and plus and plus[0] & 1:
        print("DVD+RW bench candidate. Physical recording and recovery untested.")
    else:
        print("DVD+RW writing unconfirmed. CD-R capabilities are independent.")


def main():
    drives = sorted(Path("/sys/class/block").glob("sr[0-9]*"))
    if not drives:
        print("No optical drive detected by Linux.")
        return 1
    failed = False
    for path in drives:
        if not re.fullmatch("sr[0-9]+", path.name):
            continue
        dev = "/dev/" + path.name
        fields = []
        for item in ("vendor", "model", "rev"):
            try:
                fields.append((path / "device" / item).read_text(errors="replace").strip())
            except OSError:
                fields.append("?")
        print(dev, *fields)
        try:
            fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
            try:
                describe(config(fd))
            finally:
                os.close(fd)
        except (OSError, ValueError) as e:
            failed = True
            print("Capabilities unknown:", e)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
