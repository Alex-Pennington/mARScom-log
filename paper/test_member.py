import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from paper.member import ALIGNMENT, PrinterOffline, run, simulate, sample_pages


SETUP = bytes.fromhex("1B 32 1B 43 00 0B 1B 4F")


class PaperTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / "position.db"
        self.paper = self.root / "paper.txt"
        self.events = Path(__file__).with_name("example.jsonl").read_text().splitlines()

    def test_immediate_and_private(self):
        output = []

        def source():
            yield self.events[0]
            self.assertEqual(len(output), 2)
            yield from self.events[1:]

        run(source(), self.state, output.append)
        self.assertEqual(output.pop(0), SETUP)
        self.assertEqual(len(output), 6)
        self.assertIn(b"GAP EVENTS 4-5", output[3])
        self.assertIn(b"LINK ACK", output[1])
        self.assertIn(b"QSL", output[2])
        for line in output:
            self.assertRegex(line, rb"^[ -~]{1,80}\r\n\Z")
        for data in (b"".join(output), self.state.read_bytes()):
            self.assertNotIn(b"PRIVATE TEST TEXT", data)

    def test_outage_and_return(self):
        self.paper.touch()

        def source():
            yield self.events[0]
            self.paper.rename(self.root / "offline")
            yield self.events[1]
            self.assertTrue(self.paper.exists())
            yield from self.events[2:]

        def reconnect(seconds):
            self.assertEqual(seconds, 1)
            (self.root / "offline").rename(self.paper)

        simulate(source(), self.root, wait=reconnect)
        data = self.paper.read_text()
        self.assertNotIn("RESTART", data)
        self.assertNotIn("DUPLICATE", data)
        self.assertEqual(data.count("M1201"), 1)
        self.assertEqual(data.count("LINK ACK"), 1)
        self.assertTrue(data.endswith("DEADLINE\n"))
        simulate(self.events, self.root)
        self.assertEqual(self.paper.read_text().count("EXPIRED"), 1)

    def test_crash_after_accept_before_checkpoint(self):
        out = []

        def crash(data):
            out.append(data)
            if data != SETUP:
                raise InterruptedError

        with self.assertRaises(InterruptedError):
            run(self.events, self.state, crash)
        run(self.events[1:], self.state, out.append)
        self.assertEqual(out.pop(0), SETUP)
        self.assertIn(b"RESTART", out[1])
        self.assertIn(b"POSSIBLE DUPLICATE", out[2])
        self.assertEqual(out[0], out[3])
        self.assertIn(b"LINK ACK", out[4])

    def test_reject_invalid_fields(self):
        for key, value in (("station", "STA03\n"), ("ref", "M1\x1b"),
                           ("detail", "PRIVATE"), ("number", True),
                           ("event", "BODY"), ("utc", "yesterday")):
            record = json.loads(self.events[0])
            record[key] = value
            out = []
            run([json.dumps(record), self.events[1]], self.root / key, out.append)
            self.assertEqual(out.pop(0), SETUP)
            self.assertIn(b"UNREADABLE EVENT", out[0])
            self.assertIn(b"LINK ACK", out[-1])
            self.assertNotIn(b"PRIVATE", b"".join(out))

    def test_sample_day(self):
        out = []
        fixture = Path(__file__).with_name("day.jsonl")
        with fixture.open("rb") as source:
            run(source, self.state, sample_pages(out.append))
        expected = fixture.parents[1] / "samples/mARScom-member-day.txt"
        self.assertEqual(out.pop(0), SETUP)
        self.assertEqual(len(out), 120)
        self.assertEqual(b"".join(out).replace(b"\r\f", b"\r\n"), expected.read_bytes())
        self.assert_feeds(out)

    def assert_feeds(self, out):
        for i, row in enumerate(out, 1):
            self.assertTrue(row.endswith(b"\r\f" if i % 60 == 0 else b"\r\n"), i)

    def test_cover_and_backlog(self):
        day = Path(__file__).with_name("day.jsonl").read_bytes().splitlines()
        expected = Path(__file__).parents[1] / "samples/mARScom-member-day.txt"
        for stop in (2, 30, 60, 61, 62, 120):
            with self.subTest(row=stop):
                out, waits = [], []
                backlog = day[:max(1, stop-2)]

                def ready():
                    return len(out) != stop or len(waits) == 3

                def wait(seconds):
                    self.assertEqual(len(out), stop)
                    waits.append(seconds)
                    if len(waits) == 1:
                        backlog.extend(day[len(backlog):])

                run(iter(backlog), self.root / str(stop), sample_pages(out.append),
                    ready=ready, wait=wait)
                self.assertEqual(out.pop(0), SETUP)
                self.assertEqual(waits, [1, 1, 1])
                self.assert_feeds(out)
                self.assertEqual(b"".join(out).replace(b"\r\f", b"\r\n"),
                                 expected.read_bytes())

    def test_restart_during_offline_wait(self):
        day = Path(__file__).with_name("day.jsonl").read_bytes().splitlines()
        for stop in (2, 30, 60, 61, 62):
            with self.subTest(row=stop):
                state = self.root / str(stop)
                out = []

                def reject(data):
                    if len(out) == stop:
                        raise PrinterOffline
                    out.append(data)

                def shutdown(seconds):
                    raise InterruptedError

                with self.assertRaises(InterruptedError):
                    run(day, state, sample_pages(reject), wait=shutdown)
                run(day, state, sample_pages(out.append))
                self.assertEqual(out.pop(0), SETUP)
                self.assertIn(b"RESTART", out[stop-1])
                self.assert_feeds(out)
                del out[stop-1]
                expected = Path(__file__).parents[1] / "samples/mARScom-member-day.txt"
                self.assertEqual(b"".join(out).replace(b"\r\f", b"\r\n"),
                                 expected.read_bytes())

    def test_plain_restart_and_gap_count_toward_form(self):
        day = Path(__file__).with_name("day.jsonl").read_bytes().splitlines()
        out = []
        run(day[:31], self.state, out.append)
        run(day[:58] + day[59:], self.state, out.append)
        self.assertEqual(out.pop(0), SETUP)
        self.assertIn(b"RESTART LAST ACCEPTED 31", out[31])
        self.assertIn(b"GAP EVENTS 59-59", out[59])
        self.assertTrue(out[60].startswith(b"00060 "))
        self.assertEqual(len(out), 117)
        self.assert_feeds(out)

    def test_legacy_state(self):
        db = sqlite3.connect(self.state)
        db.execute("CREATE TABLE position(id INTEGER PRIMARY KEY, last INTEGER, pending TEXT)")
        db.execute("INSERT INTO position VALUES(1,1,NULL)")
        db.commit()
        db.close()
        out = []
        run(self.events, self.state, out.append)
        self.assertIn(b"RESTART LAST ACCEPTED 1", out[0])
        self.assertIn(b"LINK ACK", out[1])

    def test_bad_input_does_not_block_replay(self):
        bad = '{"number":2,"body":"SECRET"}'
        source = [self.events[0], bad, b"\xffSECRET", "{SECRET", self.events[2]]
        out = []
        run(source, self.state, out.append)
        self.assertEqual(out.pop(0), SETUP)
        self.assertIn(b"UNREADABLE EVENT 00002", out[1])
        self.assertEqual(len(out), 5)
        self.assertIn(b"QSL", out[-1])
        run(source, self.state, out.append)
        for data in (b"".join(out), self.state.read_bytes()):
            self.assertNotIn(b"SECRET", data)
        self.assertEqual(b"".join(out).count(b"UNREADABLE EVENT 00002"), 1)
        self.assertIn(b"RESTART LAST ACCEPTED 3", out[5])

    def test_alignment(self):
        out = []
        run(ALIGNMENT, self.state, out.append)
        expected = [SETUP]
        for sheet in (1, 2, 3):
            expected.append(f"SHEET {sheet} LINE 1\r\n".encode())
            expected.extend([b"\r\n"] * 58)
            expected.append(f"SHEET {sheet} LINE 60\r\f".encode())
        self.assertEqual(out, expected)
        for source in (ALIGNMENT, self.events):
            with self.assertRaises(ValueError):
                run(source, self.state, self.fail)
        state = self.root / "log"
        run(self.events, state, out.append)
        with self.assertRaises(ValueError):
            run(ALIGNMENT, state, self.fail)

    def test_setup_interrupted_before_checkpoint(self):
        out = []

        def crash(data):
            out.append(data)
            raise InterruptedError

        with self.assertRaises(InterruptedError):
            run(self.events, self.state, crash)
        run(self.events, self.state, out.append)
        self.assertEqual(out[:2], [SETUP, SETUP])
        self.assertIn(b"RESTART", out[2])
        self.assertIn(b"00001 ", out[3])

    def test_offline_during_setup(self):
        out, waits = [], []

        def accept(data):
            if len(waits) == 1:
                self.assertEqual(data, SETUP)
                raise PrinterOffline
            out.append(data)

        run(self.events, self.state, accept, ready=lambda: bool(waits), wait=waits.append)
        self.assertEqual(waits, [1, 1])
        self.assertEqual(out[0], SETUP)
        self.assertEqual(out.count(SETUP), 1)
        self.assertTrue(out[1].startswith(b"00001 "))
