import contextlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import journal as j
import mars as m
import marsprobe
import optical as opt

HERE = Path(__file__).resolve().parent


def expected(n):
    return b"".join(s[:-1].ljust(80) + b"\n" for s in m.simulate(n))


class TestCDR(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.p = Path(root.name)
        self.iso = self.p / "a.iso"
        self.spool = self.p / "queue.db"
        self.c = m.spool(self.spool)
        self.addCleanup(self.c.close)

    def runcli(self, *args, data=None, ok=True):
        p = subprocess.run(
            [sys.executable, str(HERE / "mars.py"), *map(str, args)],
            input=data,
            cwd=self.p,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(p.returncode, 0 if ok else 1, p.stderr)
        return p.stdout

    def setup_rows(self, n, batches=1):
        list(m.enqueue(self.c, m.simulate(n)))
        for _ in range(batches):
            m.commit(self.c, self.iso, n // batches)

    def damage(self, k, offset=512):
        sector, length = opt.inventory(self.iso)[j.filename(k)]
        with self.iso.open("r+b") as f:
            f.seek(sector * 2048 + offset)
            f.write(b"!")

    def test_01_single_full_line(self):
        row = b"0123456789" * 8
        self.runcli("log", self.spool, data=row + b"\r\n")
        self.runcli("commit", self.spool, self.iso)
        self.assertEqual(self.runcli("recover", self.iso), row + b"\n")

    def test_02_thousand(self):
        self.setup_rows(1000)
        self.assertEqual(self.runcli("recover", self.iso), expected(1000))

    def test_03_historical_sessions(self):
        self.setup_rows(30, 3)
        for n in range(1, 4):
            self.assertEqual(self.runcli("recover", self.iso, "--session", n), expected(n * 10))

    def test_04_interrupted_commit(self):
        self.setup_rows(5)
        list(m.enqueue(self.c, m.simulate(7)))
        before = self.iso.read_bytes()
        with mock.patch("optical.os.replace", side_effect=OSError("failed before publish")):
            with self.assertRaises(OSError):
                m.commit(self.c, self.iso)
        self.assertEqual(self.iso.read_bytes(), before)
        self.assertEqual(m.state(self.c)["queued"], 7)
        with mock.patch("mars.remember", side_effect=OSError("after publish before receipt")):
            with self.assertRaises(OSError):
                m.commit(self.c, self.iso)
        self.assertEqual(m.state(self.c)["queued"], 7)
        self.assertIn("Reconciled", m.commit(self.c, self.iso))
        self.assertEqual(m.process([self.iso])["rows"], 12)
        self.assertEqual(len(opt.inventory(self.iso)), 2)

    def test_05_final_damage(self):
        self.setup_rows(90, 3)
        self.damage(3)
        self.assertEqual(self.runcli("recover", self.iso, ok=False), b"")
        self.assertEqual(self.runcli("salvage", self.iso, ok=False), expected(60))
        self.assertEqual(self.runcli("recover", self.iso, "--session", 2), expected(60))

    def test_06_intermediate_damage(self):
        self.setup_rows(90, 3)
        self.damage(2, 13)
        self.assertEqual(self.runcli("salvage", self.iso, ok=False), expected(30))
        history = self.p / "history.db"
        m.process([self.iso], session=1, replay=history)
        with self.assertRaises(ValueError):
            m.process([self.iso], replay=history)
        with contextlib.closing(sqlite3.connect(history)) as c:
            self.assertEqual(c.execute("select count(*) from history").fetchone()[0], 30)

    def test_07_gap(self):
        self.setup_rows(30, 3)
        # A real ISO with batch 2 omitted but an intact batch 3.
        partial = self.p / "missing.iso"
        extents = opt.inventory(self.iso)
        for n in (1, 3):
            name = j.filename(n)
            opt.write_session(
                partial,
                name,
                opt.read_blob(self.iso, extents[name]),
                {} if n == 1 else opt.inventory(partial),
                0,
            )
        self.assertEqual(self.runcli("salvage", partial, ok=False), expected(10))
        self.runcli("verify", partial, ok=False)

    def test_08_budget(self):
        list(m.enqueue(self.c, m.simulate(60)))
        k = 0
        while m.state(self.c)["estimated_free_sectors"] >= j.cost(1, k == 0):
            m.commit(self.c, self.iso, 1)
            k += 1
        self.assertEqual(k, 49)
        with self.assertRaisesRegex(ValueError, "full"):
            m.commit(self.c, self.iso, 1)
        self.assertEqual(m.state(self.c)["queued"], 11)
        self.assertEqual(self.runcli("recover", self.iso), expected(k))

    def test_09_rotation(self):
        self.setup_rows(30)
        b = self.p / "b.iso"
        list(m.enqueue(self.c, m.simulate(17)))
        with self.assertRaises(ValueError):
            m.commit(self.c, b)
        m.commit(self.c, b, next_disc=True)
        self.assertEqual(self.runcli("recover", self.iso, b), expected(30) + expected(17))
        self.runcli("verify", b, self.iso, ok=False)
        self.runcli("verify", self.iso, "--tip", m.state(self.c)["digest"], ok=False)
        self.runcli("verify", self.iso, b, "--tip", m.state(self.c)["digest"])

    def test_10_replay(self):
        self.setup_rows(100, 2)
        h = self.p / "history.db"
        self.assertEqual(m.process([self.iso], replay=h)["inserted"], 100)
        self.assertEqual(m.process([self.iso], replay=h)["inserted"], 0)
        with contextlib.closing(sqlite3.connect(h)) as c:
            c.execute("update history set line='CONFLICT' where seq=1")
            c.commit()
        with self.assertRaisesRegex(ValueError, "conflict"):
            m.process([self.iso], replay=h)

    def test_11_telemetry_and_printer(self):
        inp = b"".join(m.simulate(125))
        echoed = self.runcli(
            "log", self.spool, "--echo", "--image", self.iso, "--every", 50, data=inp
        )
        self.assertEqual(echoed, expected(125).replace(b"\n", b"\r\n"))
        self.assertEqual(m.state(self.c)["queued"], 25)
        self.runcli("commit", self.spool, self.iso)
        self.assertEqual(self.runcli("recover", self.iso), expected(125))

    def test_12_host_loss(self):
        self.setup_rows(900, 3)
        self.c.close()
        # Only media and independently installed recovery programs in a fresh directory.
        with tempfile.TemporaryDirectory() as home:
            for f in ("mars.py", "optical.py", "packet.py", "journal.py"):
                shutil.copy(HERE / f, home)
            shutil.copy(self.iso, Path(home) / "only.iso")
            for f in self.p.glob("queue.db*"):
                f.unlink()
            got = subprocess.check_output(
                [sys.executable, "mars.py", "recover", "only.iso"], cwd=home, stderr=subprocess.PIPE
            )
            self.assertEqual(got, expected(900))

    def test_13_malformed_input(self):
        for line in [b"\x1b\n", b"A" * 81 + b"\n", b"torn", b"\xff\n", b"\r\r\n"]:
            self.runcli("log", self.spool, data=line, ok=False)
        self.assertEqual(m.state(self.c)["queued"], 0)
        list(m.enqueue(self.c, [b"\n"]))
        m.commit(self.c, self.iso)
        self.assertEqual(self.runcli("recover", self.iso), b" " * 80 + b"\n")

    def test_14_wrong_media(self):
        self.setup_rows(6)
        alt = self.p / "other.iso"
        with contextlib.closing(m.spool(self.p / "other.db")) as c:
            list(m.enqueue(c, m.simulate(6)))
            m.commit(c, alt)
        old = alt.read_bytes()
        list(m.enqueue(self.c, m.simulate(1)))
        with self.assertRaises(ValueError):
            m.commit(self.c, alt)
        self.assertEqual(old, alt.read_bytes())
        with self.assertRaises(ValueError):
            m.commit(self.c, Path("/dev/sr0"))
        with self.assertRaises(ValueError):
            m.commit(self.c, Path("/dev/sda"))
        with self.assertRaises(ValueError):
            m.commit(self.c, self.iso, burn=True)

    def test_15_probe(self):
        response = bytes.fromhex("00000014 00000009 00000308 00080000 00090100 002d0100")
        current, profiles, features = marsprobe.parse(response)
        self.assertEqual((current, profiles), (9, [8, 9]))
        self.assertIn(45, features)
        with self.assertRaises(ValueError):
            marsprobe.parse(response[:-1])

    def test_16_truncated_iso(self):
        self.setup_rows(4000, 2)
        extent = opt.inventory(self.iso)[j.filename(2)]
        with self.iso.open("r+b") as f:
            f.truncate(extent[0] * 2048 + extent[1] // 2)
        self.assertEqual(self.runcli("recover", self.iso, ok=False), b"")
        self.assertEqual(self.runcli("recover", self.iso, "--session", 1), expected(2000))

    def test_17_batch_boundaries(self):
        self.assertEqual(j.cost(12, True), 11701)
        self.assertEqual(j.cost(13, True), 11702)
        with mock.patch("journal.CAPACITY", 11701):
            list(m.enqueue(self.c, m.simulate(13)))
            m.commit(self.c, self.iso)
            self.assertEqual(m.state(self.c)["queued"], 1)
            self.assertEqual(m.state(self.c)["estimated_free_sectors"], 0)

    def test_18_resume(self):
        self.setup_rows(24, 3)
        new = self.p / "replace.db"
        digest = m.state(self.c)["digest"]
        self.runcli("resume", new, self.iso, "--tip", "f" * 64, ok=False)
        self.assertFalse(new.exists())
        self.runcli("resume", new, self.iso, "--tip", digest)
        self.runcli("resume", new, self.iso, "--tip", digest, ok=False)
        self.runcli("log", new, data=b"AFTER RESTART\n")
        self.runcli("commit", new, self.iso)
        result = m.process([self.iso])
        self.assertEqual(result["stream"], m.state(self.c)["stream"])
        self.assertEqual(result["rows"], 25)
        self.assertEqual(
            self.runcli("recover", self.iso), expected(24) + b"AFTER RESTART".ljust(80) + b"\n"
        )

    def test_19_directory_loss(self):
        self.setup_rows(30, 3)
        tip = m.state(self.c)["digest"]
        # Remove all ISO primary volume descriptor signatures.
        data = self.iso.read_bytes()
        self.assertIn(b"CD001", data)
        self.iso.write_bytes(data.replace(b"CD001", b"XXXXX"))
        self.runcli("verify", self.iso, ok=False)
        got = subprocess.run(
            [sys.executable, str(HERE / "rescue.py"), str(self.iso), "--tip", tip],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertEqual(got.stdout, expected(30))

    def test_20_persistent_queue_after_kill(self):
        p = subprocess.Popen(
            [sys.executable, str(HERE / "mars.py"), "log", str(self.spool), "--echo"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        try:
            p.stdin.write(b"ROW ONE\nINCOMPLETE")
            p.stdin.flush()
            self.assertEqual(p.stdout.readline(), b"ROW ONE".ljust(80) + b"\r\n")
        finally:
            p.kill()
            p.wait(timeout=5)
            p.stdin.close()
            p.stdout.close()
        self.assertEqual(m.state(self.c)["queued"], 1)
        m.commit(self.c, self.iso)
        self.assertEqual(self.runcli("recover", self.iso), b"ROW ONE".ljust(80) + b"\n")

    def test_21_background_recorder(self):
        import time

        p = subprocess.Popen(
            [
                sys.executable,
                str(HERE / "mars.py"),
                "watch",
                str(self.spool),
                str(self.iso),
                "--seconds",
                "2",
                "--every",
                "10",
            ],
            stderr=subprocess.PIPE,
        )
        try:
            list(m.enqueue(self.c, m.simulate(11)))
            end = time.monotonic() + 10
            while m.state(self.c)["queued"] and time.monotonic() < end:
                time.sleep(0.1)
            self.assertEqual(m.state(self.c)["queued"], 0)
        finally:
            p.terminate()
            p.wait(timeout=5)
            p.stderr.close()
        result = m.process([self.iso])
        self.assertEqual((result["rows"], result["batches"]), (11, 2))

    def test_22_mock_drive_guards(self):
        path = Path("/dev/sr900")
        with (
            mock.patch.object(opt, "address", return_value=str(path)),
            mock.patch.object(opt.os, "open", return_value=77),
            mock.patch.object(opt.os, "close"),
            mock.patch.object(marsprobe, "config", return_value=b""),
            mock.patch.object(marsprobe, "parse", return_value=(9, [8, 9], {})) as probe,
            mock.patch.object(
                opt,
                "xor",
                return_value="Media status : is blank\nMedia blocks : 0 readable , 359850 writable , 359850 overall",
            ) as toc,
        ):
            opt.check_drive(path, True, 12000)
            with self.assertRaises(ValueError):
                opt.check_drive(path, False, 12000)
            with self.assertRaises(ValueError):
                opt.check_drive(path, True, 360000)
            toc.return_value = "Media status : is written , is appendable\nMedia blocks : 10 readable , 12001 writable , 12011 overall"
            opt.check_drive(path, False, 12000)
            probe.return_value = (26, [9, 26], {})
            with self.assertRaises(ValueError):
                opt.check_drive(path, False, 12000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
