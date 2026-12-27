from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import checkpoint as cp
import journal
import mars
import packet


class Adaptive(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.target = self.dir / "disc.pkt"
        self.c = mars.spool(self.dir / "station.db")
        self.addCleanup(self.c.close)
        self.policy = cp.load(Path(__file__).with_name("policy.json"))
        self.receipts = []

    def add(self, n, line=b"RX example"):
        list(mars.enqueue(self.c, [line + b"\n"] * n))

    def drain(self, force=None, now=None):
        cp.drain(self.c, self.target, self.policy, force, now, self.receipts.append)

    def test_boundary_and_telemetry(self):
        self.add(49)
        self.add(40, b"00051 ION X")
        self.drain()
        self.assertFalse(self.target.exists())
        self.add(1, b"TX sent")
        self.drain()
        self.assertEqual(self.receipts[0]["committed"], 90)
        self.assertLessEqual(len(self.receipts[0]["marker"]), 80)
        self.assertEqual(mars.process([self.target])["rows"], 90)

    def test_custom_and_forced(self):
        self.policy["critical_messages"] = 3
        self.add(7, b"UNKNOWN text")
        self.drain()
        self.assertEqual([x["committed"] for x in self.receipts], [3, 6])
        self.drain("operator")
        self.drain("shutdown")
        self.assertEqual([x["reason"] for x in self.receipts], ["critical", "critical", "operator"])
        self.add(1)
        self.drain("shutdown")
        self.assertEqual(self.receipts[-1]["reason"], "shutdown")

    def test_timeout_on_idle(self):
        self.add(1, b"SEI 3")
        stamp = self.c.execute("select stamp from queue").fetchone()[0]
        start = (
            datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
        )
        self.drain(now=start + 3599)
        self.assertFalse(self.receipts)
        self.drain(now=start + 3600)
        self.assertEqual(self.receipts[0]["reason"], "age")

    def test_size_configuration_and_shutdown(self):
        self.add(256, b"TEL voltage")
        self.add(1, b"SYS CONFIG changed")
        self.add(1, b"SHUTDOWN requested")
        self.drain()
        self.assertEqual([x["reason"] for x in self.receipts], ["bytes", "config", "shutdown"])

    def test_failure_and_receipt_interruption(self):
        self.add(50)
        with (
            patch.object(packet, "write_session", side_effect=OSError("write failed")),
            self.assertRaises(OSError),
        ):
            self.drain()
        self.assertEqual(mars.state(self.c)["queued"], 50)
        self.assertEqual(self.receipts, [])
        with (
            patch.object(mars, "remember", side_effect=OSError("interrupted")),
            self.assertRaises(OSError),
        ):
            self.drain()
        self.assertEqual(self.receipts, [])
        old = self.target.read_bytes()
        self.drain()
        self.assertEqual(self.target.read_bytes(), old)
        self.assertEqual(self.receipts[0]["committed"], 50)

    def test_rollover_and_restore(self):
        with patch.object(journal, "CAPACITY", 11422):
            self.add(150)
            self.drain()
            media = [self.target, self.dir / "disc-0002.pkt"]
            self.assertEqual([x["volume"] for x in self.receipts], [1, 1, 2])
            self.assertEqual(mars.process(media)["rows"], 150)
            tip = self.receipts[-1]["digest"]
            new = self.dir / "new.db"
            result = mars.resume(media, new, tip)
            self.assertEqual(result["estimated_free_sectors"], 11)
            self.assertEqual(result["committed"], 150)
            with self.assertRaises(ValueError):
                mars.process(media[:1], expected_tip=tip)

    def test_bad_config(self):
        import json

        for n in (0, -1, 1.5, False):
            cfg = self.dir / "bad.json"
            cfg.write_text(json.dumps(dict(self.policy, critical_messages=n)))
            with self.assertRaises(ValueError):
                cp.load(cfg)

    def test_damage_blocks_later_writes(self):
        self.add(50)
        self.drain()
        with self.target.open("r+b") as f:
            f.seek(555)
            f.write(b"!")
        self.add(50)
        with self.assertRaises(ValueError):
            self.drain()
        self.assertEqual(mars.state(self.c)["queued"], 50)
        self.assertEqual(len(self.receipts), 1)

    def test_two_media_same_events(self):
        self.add(100)
        self.drain()
        with mars.spool(self.dir / "other.db") as other:
            list(mars.enqueue(other, [b"RX example\n"] * 100))
            iso = self.dir / "test.iso"
            cp.drain(other, iso, self.policy, emit=lambda _: None)
            self.assertEqual(mars.process([iso])["rows"], 100)
            self.assertEqual(mars.process([iso], session=1)["rows"], 50)
            self.assertEqual(mars.state(other)["estimated_free_sectors"], 359850 - 18908)
        self.assertEqual(mars.state(self.c)["estimated_free_sectors"], 359850 - 11422)

    def test_fault_record_only(self):
        self.add(1, b"ION normal")
        self.add(1, b"SYS FAULT power")
        self.add(1, b"RX later")
        self.drain()
        self.assertEqual(self.receipts[0]["reason"], "fault")
        self.assertEqual(self.receipts[0]["committed"], 2)
        self.assertEqual(mars.state(self.c)["queued"], 1)

    def test_over_49_checkpoints(self):
        self.add(5001)
        self.drain()
        self.assertEqual(len(self.receipts), 100)
        self.assertEqual(self.receipts[-1]["volume"], 1)
        self.assertEqual(mars.process([self.target])["rows"], 5000)
        self.assertEqual(mars.state(self.c)["queued"], 1)

    def test_cloud_only(self):
        self.add(50)
        with self.assertRaises(ValueError):
            cp.drain(self.c, Path("/dev/sr0"), self.policy)
        self.assertEqual(mars.state(self.c)["queued"], 50)
