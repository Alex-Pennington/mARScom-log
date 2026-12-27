"""In-memory MMC transport shared by tests and characterization."""

import mmc


class OpticalEmulator:
    """Small stateful MMC fixture. Deliberately does not emulate optical physics."""

    model = "DVD+-RW GU90N"
    firmware = "test"
    writable = True

    def __init__(self):
        self.trace = []
        self.phase = "idle"
        self.page = bytes.fromhex("053201040800") + bytes(46)
        self.config = bytes.fromhex(
            "0000001c 00000009 00000308 00080000 00090100 00210108 00010001 07000000"
        )
        self.disc = 0
        self.nwa = 0
        self.store = {}
        self.fail = None

    def io(self, cdb, n=0, out=b""):
        op = cdb[0]
        self.trace.append(op)
        addr = int.from_bytes(cdb[2:6], "big")
        size = int.from_bytes(cdb[7:9], "big")
        if op == 0x46:
            return self.config
        if op == 0x51:
            return bytes([0, 32, self.disc]) + bytes(31)
        if op == 0x5A:
            if cdb != bytes.fromhex("5a080500000000010000"):
                raise AssertionError("MODE SENSE")
            return bytes.fromhex("003a000000000000") + self.page
        if op == 0x55:
            if cdb != bytes.fromhex("55100000000000003c00") or out[8:22] != bytes.fromhex(
                "0532000508070000000000000000"
            ):
                raise AssertionError("MODE SELECT")
            if self.fail != "ignored":
                self.page = out[8:]
            return b""
        if op == 0x52:
            if self.phase != "idle" or addr != (1 if self.store else 255) or cdb[1] != 1:
                raise AssertionError("Track query ordering")
            flags = 0x21 if self.store else 0x40
            if self.fail == "fixed" and self.store:
                flags |= 16
            v = 0 if self.fail == "invalid" else 1
            return (
                bytes([0, 34, 1, 1, 0, 5, flags, v])
                + bytes(4)
                + mmc.u32(self.nwa)
                + mmc.u32(359844 - self.nwa)
                + bytes(16)
            )
        if op == 0x2A:
            if (
                self.phase != "idle"
                or addr != self.nwa
                or size * 2048 != len(out)
                or addr in self.store
            ):
                raise AssertionError("Invalid write address or size")
            self.pending = out
            self.phase = "busy"
            return b""
        if op == 0x35:
            if self.phase != "busy" or cdb != b"5" + bytes(9):
                raise AssertionError("Expected non-immediate flush")
            if self.fail == "sync":
                raise OSError("flush failed")
            self.store[self.nwa] = self.pending
            self.nwa += len(self.pending) // 2048 + (6 if self.fail == "gap" else 7)
            self.phase = "idle"
            return b""
        if op == 0x28:
            if self.phase != "idle" or size * 2048 != n:
                raise AssertionError("Wrong read")
            return bytes(n) if self.fail == "read" else self.store[addr]
        raise AssertionError("Unexpected command")
