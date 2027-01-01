import json
import tempfile
import unittest
from pathlib import Path

from paper.member import run, simulate, sample_pages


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
            self.assertEqual(len(output), 1)
            yield from self.events[1:]

        run(source(), self.state, output.append)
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
            self.fail("read past outage")

        with self.assertRaises(FileNotFoundError):
            simulate(source(), self.root)
        (self.root / "offline").rename(self.paper)
        simulate(self.events, self.root)
        data = self.paper.read_text()
        self.assertIn("RESTART LAST ACCEPTED 1", data)
        self.assertIn("POSSIBLE DUPLICATE EVENT 00002", data)
        self.assertEqual(data.count("M1201"), 1)
        self.assertEqual(data.count("LINK ACK"), 1)
        self.assertTrue(data.endswith("DEADLINE\n"))
        simulate(self.events, self.root)
        self.assertEqual(self.paper.read_text().count("EXPIRED"), 1)

    def test_crash_after_accept_before_checkpoint(self):
        out = []

        def crash(data):
            out.append(data)
            raise InterruptedError

        with self.assertRaises(InterruptedError):
            run(self.events, self.state, crash)
        run(self.events[1:], self.state, out.append)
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
            self.assertIn(b"UNREADABLE EVENT", out[0])
            self.assertIn(b"LINK ACK", out[-1])
            self.assertNotIn(b"PRIVATE", b"".join(out))

    def test_sample_day(self):
        out = []
        fixture = Path(__file__).with_name("day.jsonl")
        with fixture.open("rb") as source:
            run(source, self.state, sample_pages(out.append))
        expected = fixture.parents[1] / "samples/mARScom-member-day.txt"
        self.assertEqual(len(out), 120)
        self.assertEqual(b"".join(out), expected.read_bytes())

    def test_bad_input_does_not_block_replay(self):
        bad = '{"number":2,"body":"SECRET"}'
        source = [self.events[0], bad, b"\xffSECRET", "{SECRET", self.events[2]]
        out = []
        run(source, self.state, out.append)
        self.assertIn(b"UNREADABLE EVENT 00002", out[1])
        self.assertEqual(len(out), 5)
        self.assertIn(b"QSL", out[-1])
        run(source, self.state, out.append)
        for data in (b"".join(out), self.state.read_bytes()):
            self.assertNotIn(b"SECRET", data)
        self.assertEqual(b"".join(out).count(b"UNREADABLE EVENT 00002"), 1)
        self.assertIn(b"RESTART LAST ACCEPTED 3", out[5])
