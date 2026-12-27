import io
import json
import subprocess
from contextlib import redirect_stdout, redirect_stderr
import sys
import tempfile
from pathlib import Path
import unittest

import bench
import journal as j
import mmc
import packets as p
from emulator import OpticalEmulator


class PacketTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.path = self.tmp / "disc.pkt"
        self.receipt = self.tmp / "log.jsonl"
        self.rows = b"X" * 80 + b"\r\n\nLAST\n"
        self.expected = b"X" * 80 + b"\n" + b" " * 80 + b"\n" + b"LAST".ljust(80) + b"\n"
        self.e = OpticalEmulator()
        self.d = mmc.Drive(self.e)

    def cli(self, name, *flags, data=b"", error=False):
        res = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("packets.py")),
                name,
                str(self.path),
                *flags,
            ],
            input=data,
            capture_output=True,
            check=False,
        )
        self.assertEqual(res.returncode, 1 if error else 0, res.stderr)
        return res.stdout

    def test_01_rows_and_geometry(self):
        for w in p.WIDTHS:
            r = json.loads(self.cli("create", "--width", str(w), data=self.rows))
            self.assertEqual(r["packets"], 3)
            self.assertEqual(
                self.cli("recover", "--width", str(w), "--tip", r["digest"]), self.expected
            )
            self.path.unlink()

    def test_02_packing(self):
        report = json.loads(self.cli("create", "--rows", "12", data=b"abc\n" * 25))
        self.assertEqual((report["packets"], report["rows"]), (3, 25))
        self.assertEqual(self.cli("recover"), (b"abc".ljust(80) + b"\n") * 25)

    def test_03_append_and_receipt(self):
        r = json.loads(self.cli("create", data=self.rows))
        saved = self.path.read_bytes()
        self.cli("append", "--tip", "0" * 64, data=b"Z\n", error=True)
        self.assertEqual(self.path.read_bytes(), saved)
        r2 = json.loads(self.cli("append", "--tip", r["digest"], data=b"Z\n"))
        self.assertEqual(r2["rows"], 4)
        self.path.write_bytes(saved)
        self.cli("verify", "--tip", r2["digest"], error=True)

    def test_04_torn_tail(self):
        self.cli("create", data=self.rows)
        self.path.write_bytes(self.path.read_bytes()[:-1])
        self.assertEqual(self.cli("recover", error=True), b"")
        self.assertEqual(self.cli("salvage", error=True), self.expected[:162])

    def test_05_damaged_middle(self):
        self.cli("create", data=self.rows)
        with self.path.open("r+b") as f:
            f.seek(8 * 2048 + 570)
            f.write(b"!")
        self.assertEqual(self.cli("salvage", error=True), self.expected[:81])

    def test_06_missing_packet(self):
        self.cli("create", data=self.rows)
        raw = self.path.read_bytes()
        self.path.write_bytes(raw[: 8 * 2048] + raw[16 * 2048 :])
        self.cli("verify", error=True)

    def test_07_invalid_lines(self):
        for malformed in (b"x" * 81 + b"\n", b"\x1b\n", b"broken", b"\xff\n"):
            with self.assertRaises(ValueError):
                list(p.lines(io.BytesIO(malformed)))

    def test_08_budget(self):
        with self.path.open("x+b") as f:
            d = p.Model(f.fileno(), 1, 8)
            last = p.record(d, p.groups(p.lines(io.BytesIO(b"a\n")), 1), 1)
            with self.assertRaises(ValueError):
                p.record(d, p.groups(p.lines(io.BytesIO(b"b\n")), 1), 1, last)

    def test_09_survey_read_only(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            bench.survey(self.d)
        self.assertEqual(self.e.trace, [0x46, 0x51, 0x5A, 0x52])
        self.assertEqual(self.d.info()["link_sizes"], [7])

    def trial(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            bench.trial(self.d, 2, 1, 0, self.receipt)

    def test_10_two_packet_order_and_fresh_reader(self):
        self.trial()
        self.assertEqual(self.e.trace[-10:], [0x52, 0x2A, 0x35, 0x52, 0x28] * 2)
        lines = [json.loads(line) for line in self.receipt.read_text().splitlines()]
        self.assertEqual([r["lba"] for r in lines], [0, 8])
        result = p.scan(mmc.Drive(self.e), 1, 0, 2, tip=lines[-1]["digest"])
        self.assertEqual(result["batch"], 2)

    def test_11_wrong_or_used_disc(self):
        for d in (1, 2, 16):
            self.e.disc = d
            with self.assertRaises(ValueError):
                self.d.prepare()
        self.e.disc = 0
        self.e.config = self.e.config[:7] + b"\x0a" + self.e.config[8:]
        with self.assertRaises(ValueError):
            self.d.prepare()
        self.assertNotIn(0x55, self.e.trace)

    def test_12_mode_ignored(self):
        self.e.fail = "ignored"
        with self.assertRaises(ValueError):
            self.trial()
        self.assertNotIn(0x2A, self.e.trace)

    def test_13_unusable_nwa(self):
        self.e.fail = "invalid"
        with self.assertRaises(ValueError):
            self.trial()
        self.assertNotIn(0x2A, self.e.trace)

    def test_14_sync_failure(self):
        self.e.fail = "sync"
        with self.assertRaises(OSError):
            self.trial()
        self.assertEqual(self.e.trace.count(0x2A), 1)
        self.assertFalse(self.receipt.read_bytes())

    def test_15_wrong_step_or_mode_or_read(self):
        for fault in ("gap", "fixed", "read"):
            self.e = OpticalEmulator()
            self.d = mmc.Drive(self.e)
            self.e.fail = fault
            self.receipt = self.tmp / fault
            with self.assertRaises(ValueError):
                self.trial()
            self.assertEqual(self.e.trace.count(0x2A), 1)
            self.assertFalse(self.receipt.read_bytes())

    def test_16_ro_guard(self):
        self.e.writable = False
        with self.assertRaises(ValueError):
            self.d.prepare()
        with self.assertRaises(ValueError):
            self.d.write(0, b"A" * 2048)
        self.assertEqual(self.e.trace, [])

    def test_17_receipt_reuse(self):
        self.receipt.write_text("keep")
        with self.assertRaises(FileExistsError):
            self.trial()
        self.assertEqual(self.e.trace, [])

    def test_18_capture_mirror(self):
        import mirror
        import sqlite3

        source = self.tmp / "source.db"
        c = sqlite3.connect(source)
        self.addCleanup(c.close)
        c.executescript(
            "create table identity(id integer, stream text);create table queue(seq integer,stamp text,line blob);"
        )
        c.execute("insert into identity values(1,?)", ("3" * 32,))
        c.execute("insert into queue values(1,?,?)", (j.utc(), b"A"))
        c.commit()
        with redirect_stdout(io.StringIO()) as out:
            mirror.mirror(source, self.path)
            mirror.mirror(source, self.path)
            c.execute("insert into queue values(2,?,?)", (j.utc(), b"B"))
            c.commit()
            mirror.mirror(source, self.path)
            self.assertEqual(len(out.getvalue().splitlines()), 2)
            c.execute("update queue set line=? where seq=1", (b"C",))
            c.commit()
            with self.assertRaises(ValueError):
                mirror.mirror(source, self.path)
        self.assertEqual(self.cli("recover"), b"A".ljust(80) + b"\n" + b"B".ljust(80) + b"\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
