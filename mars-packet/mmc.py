"""Restricted Linux SG_IO transport for an opt-in GU90N experiment."""

import ctypes as C
import os
import re
from pathlib import Path
import stat
import struct

from journal import require
from marsprobe import SG, parse
from packets import SECTOR, WIDTHS


def u32(value):
    return struct.pack(">I", value)


def u16(value):
    return struct.pack(">H", value)


def command(op, flag=0, address=0, size=0):
    return bytes([op, flag]) + u32(address) + bytes(1) + u16(size) + bytes(1)


class SGDevice:
    def __init__(self, path, write=False):
        require(re.fullmatch("/dev/sr[0-9]+", path), "Expected /dev/srN")
        sys = Path("/sys/class/block") / Path(path).name
        self.model = (sys / "device/model").read_text().strip()
        self.firmware = (sys / "device/rev").read_text().strip()
        require((sys / "device/type").read_text().strip() == "5", "Optical drives only")
        self.writable = write
        require(not write or re.search(r"\bGU90N\b", self.model, re.I), "Trial restricted to GU90N")
        self.fd = os.open(
            path, (os.O_RDWR | os.O_EXCL if write else os.O_RDONLY) | os.O_NONBLOCK | os.O_NOFOLLOW
        )
        try:
            s = os.fstat(self.fd)
            require(
                stat.S_ISBLK(s.st_mode)
                and (sys / "dev").read_text().strip()
                == f"{os.major(s.st_rdev)}:{os.minor(s.st_rdev)}",
                "Optical device identity mismatch",
            )
        except BaseException:
            os.close(self.fd)
            raise

    def close(self):
        os.close(self.fd)

    def io(self, cdb, n=0, out=b""):
        op = cdb[0]
        require(
            op in (0x46, 0x51, 0x52, 0x5A, 0x28) or (self.writable and op in (0x55, 0x2A, 0x35)),
            "Unexpected command",
        )
        require(len(cdb) == 10 and not (n and out), "Invalid transfer")
        cmd = C.create_string_buffer(cdb, 10)
        sense = C.create_string_buffer(64)
        length = n or len(out)
        data = C.create_string_buffer(bytes(out), max(1, length))
        h = SG(
            ord("S"),
            -3 if n else (-2 if out else -1),
            10,
            64,
            0,
            length,
            C.addressof(data),
            C.addressof(cmd),
            C.addressof(sense),
            120000,
        )
        ioctl = C.CDLL(None, use_errno=True).ioctl
        ioctl.argtypes = (C.c_int, C.c_ulong, C.c_void_p)
        if ioctl(self.fd, 0x2285, C.byref(h)) < 0:
            raise OSError(C.get_errno(), os.strerror(C.get_errno()))
        require(
            not (h.info & 1 or h.status or h.host or h.driver) and 0 <= h.resid <= n,
            f"MMC {op:02X} failed. Sense {sense.raw[: h.actualsense].hex()} residual {h.resid}",
        )
        return data.raw[: n - h.resid]


def features(raw):
    current, profiles, f = parse(raw)
    desc = f.get(0x21, b"")
    links = []
    active = False
    if 0x21 in f:
        require(len(desc) >= 4 and len(desc) >= 4 + desc[3], "Invalid incremental feature")
        links = list(desc[4 : 4 + desc[3]])
        i = 8
        while i < int.from_bytes(raw[:4], "big") + 4:
            if raw[i : i + 2] == b"\x00\x21":
                active = bool(raw[i + 2] & 1)
                break
            i += 4 + raw[i + 3]
    return dict(
        current_profile=current,
        cd_r_profile=9 in profiles,
        incremental_feature=0x21 in f,
        incremental_current=active,
        link_sizes=links,
    )


def page05(raw):
    require(len(raw) >= 10, "Short MODE SENSE")
    start = 8 + int.from_bytes(raw[6:8], "big")
    require(len(raw) >= start + 2 and raw[start] & 0x7F == 5, "No write parameters page")
    p = raw[start : start + 2 + raw[start + 1]]
    require(len(p) >= 14 and len(p) == 2 + p[1], "Short parameters page")
    return p


def settings(page):
    return dict(
        write_type=page[2] & 15,
        test_write=bool(page[2] & 16),
        track_mode=page[3] & 15,
        fixed=bool(page[3] & 32),
        block_type=page[4] & 15,
        packet_size=int.from_bytes(page[10:14], "big"),
    )


def parameters(page):
    # Write Type 0, incremental data track, FP clear, Mode 1 2048 user bytes.
    p = bytearray(page)
    p[0] = 5
    p[2] = 0
    p[3] = 5
    p[4] = 8
    p[5] = 7
    p[8] = 0
    p[10:14] = bytes(4)
    return bytes(8) + p


class Drive:
    widths = WIDTHS

    def __init__(self, transport):
        self.dev = transport
        self.io = transport.io
        self.started = False
        self.armed = False
        self.expected = None
        self.pending = False
        self.written = 0

    def sense(self):
        return page05(self.io(command(0x5A, 8, 5 << 24, 256), 256))

    def info(self):
        info = features(self.io(command(0x46, size=4096), 4096))
        disc = self.io(command(0x51, size=34), 34)
        require(len(disc) >= 8, "Short disc information")
        info.update(
            disc_state=disc[2] & 3,
            erasable=bool(disc[2] & 16),
            model=self.dev.model,
            firmware=self.dev.firmware,
        )
        return info

    def track(self):
        # Invisible track on blank media. Explicit track 1 once writing starts.
        address = 1 if self.started else 0xFF
        r = self.io(command(0x52, 1, address, 36), 36)
        require(len(r) >= 28 and int.from_bytes(r[:2], "big") >= 26, "Short track information")
        return dict(
            number=r[2],
            packet=bool(r[6] & 32),
            fixed=bool(r[6] & 16),
            damaged=bool(r[5] & 32),
            valid=bool(r[7] & 1),
            nwa=int.from_bytes(r[12:16], "big"),
            free=int.from_bytes(r[16:20], "big"),
        )

    def position(self):
        t = self.track()
        require(t["valid"] and not t["damaged"], "NWA unavailable or track damaged")
        if self.started:
            require(
                t["number"] == 1 and t["packet"] and not t["fixed"], "Not variable-packet track 1"
            )
        require(t["nwa"] < 360000, "Address out of CD-R range")
        self.expected = t["nwa"]
        return t["nwa"], t["free"]

    def prepare(self):
        require(self.dev.writable and not self.armed and not self.started, "Not a fresh trial")
        info = self.info()
        require(
            info["cd_r_profile"]
            and info["current_profile"] == 9
            and info["disc_state"] == 0
            and not info["erasable"],
            "Only blank write-once CD-R accepted",
        )
        require(self.position()[0] == 0, "Expected initial NWA zero")
        buf = parameters(self.sense())
        self.io(command(0x55, 16, size=len(buf)), out=buf)
        active = settings(self.sense())
        require(
            active
            == dict(
                write_type=0,
                test_write=False,
                track_mode=5,
                fixed=False,
                block_type=8,
                packet_size=0,
            ),
            "Variable packet parameters not accepted",
        )
        require(self.position()[0] == 0, "Unexpected starting address")
        self.armed = True

    def write(self, pos, data):
        width = len(data) // SECTOR
        require(
            self.armed
            and not self.pending
            and self.written < 64
            and pos == self.expected
            and width in self.widths
            and len(data) == width * SECTOR,
            "Trial write refused",
        )
        self.expected = None
        self.pending = True
        self.io(command(0x2A, address=pos, size=width), out=data)
        self.started = True
        self.written += 1

    def sync(self):
        require(self.pending, "No packet to sync")
        self.io(command(0x35))
        self.pending = False

    def read(self, pos, width):
        require(width in self.widths and 0 <= pos < 360000, "Invalid read request")
        return self.io(command(0x28, address=pos, size=width), width * SECTOR)
