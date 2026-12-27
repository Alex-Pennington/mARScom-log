import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import characterize as c


class Characterization(unittest.TestCase):
    def setUp(self):
        self.dev = c.OpticalEmulator()
        self.dev.firmware = "A1C3"
        self.events = []
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = Path(tmp.name) / "trial.jsonl"

    def event(self, kind, **fields):
        self.events.append((kind, fields))

    def run_plan(self, sizes=c.SIZES, **kw):
        c.run(self.dev, sizes, self.event, **kw)

    def cli(self, *args):
        with patch("sys.argv", ["characterize.py", *args, "--log", str(self.log)]):
            c.main()

    def test_full_sweep(self):
        self.run_plan()
        self.assertEqual(list(self.dev.store), [0, 307, 570, 705, 776, 815, 838, 853, 864, 873])
        self.assertEqual(self.dev.nwa, 881)
        self.assertEqual(self.dev.trace.count(0x28), 65)
        self.assertEqual(self.dev.trace.count(0x35), 10)
        self.assertEqual([len(v)//2048 for v in self.dev.store.values()], list(c.SIZES))
        self.assertEqual(len({v[i:i+2048] for v in self.dev.store.values()
                              for i in range(0, len(v), 2048)}), 811)
        writes = [v["cdb"] for k, v in self.events if k == "command" and v["cdb"].startswith("2a")]
        self.assertEqual(writes[0], "2a000000000000012c00")
        self.assertEqual(len(writes), 10)
        self.dev.trace.clear()
        self.dev.writable = False
        self.run_plan(verify_only=True)
        self.assertEqual(self.dev.trace, [0x28]*10)

    def test_subsequence_and_delay(self):
        with patch("characterize.time.sleep") as pause:
            self.run_plan([300, 1], delay=5)
        self.assertEqual(pause.call_count, 2)
        self.assertEqual(self.dev.nwa, 315)

    def test_invalid_plans(self):
        for sizes in ([], [1], [300, 300], [300, 5], [300, 1, 2]):
            with self.assertRaises(ValueError):
                self.run_plan(sizes)
        self.assertFalse(self.dev.trace)

    def test_bad_media(self):
        self.dev.disc = 1
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertNotIn(0x55, self.dev.trace)
        self.assertNotIn(0x2a, self.dev.trace)

    def test_writer_identity(self):
        self.dev.firmware = "other"
        with self.assertRaises(ValueError):
            self.run_plan()
        self.assertFalse(self.dev.trace)

    def test_stop_on_failure(self):
        for fault in ("ignored", "invalid", "sync", "gap", "fixed", "read"):
            with self.subTest(fault=fault):
                self.dev = c.OpticalEmulator()
                self.dev.firmware = "A1C3"
                self.dev.fail = fault
                with self.assertRaises((ValueError, OSError)):
                    self.run_plan()
                self.assertLessEqual(self.dev.trace.count(0x2a), 1)
                self.assertFalse(any(k == "passed" for k, _ in self.events))

    def test_deferred_error(self):
        original = self.dev.io
        def deferred(cdb, n=0, out=b""):
            if cdb[0] == 0x28:
                raise ValueError("MMC 28 failed. Sense 710003000000000a00000000110500000000 residual 0")
            return original(cdb, n, out)
        self.dev.io = deferred
        with self.assertRaisesRegex(ValueError, "710003"):
            self.run_plan()
        self.assertEqual(self.dev.nwa, 307)
        self.assertEqual(self.events[-1][0], "command_error")
        self.assertFalse(any(k == "passed" for k, _ in self.events))

    def test_previous_packet_corruption(self):
        original = self.dev.io
        def corrupt(cdb, n=0, out=b""):
            data = original(cdb, n, out)
            if cdb[0] == 0x28 and len(self.dev.store) == 2 and n == 300*2048:
                return data[:-1] + bytes([data[-1] ^ 1])
            return data
        self.dev.io = corrupt
        with self.assertRaisesRegex(ValueError, "614399"):
            self.run_plan()
        self.assertEqual(self.events[-1][1]["sector"], 299)
        self.assertEqual(self.dev.trace.count(0x2a), 2)

    def test_no_optical_access(self):
        with patch("mmc.SGDevice") as sg, patch("sys.stdout"):
            self.cli("simulate")
            with self.assertRaises(FileExistsError):
                self.cli("burn", "--device", "/dev/sr0", "--burn-blank-gu90n-cdr")
            for args in (["burn", "--device", "/dev/sr0"], ["simulate", "--device", "/dev/sr0"],
                         ["verify", "--device", "/dev/sr0", "--burn-blank-gu90n-cdr"]):
                with self.assertRaises(ValueError):
                    self.cli(*args)
            sg.assert_not_called()
        events = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual(events[-1]["projected_nwa"], 881)

    def test_queue_guard(self):
        with patch("mmc.SGDevice") as sg, patch("characterize.limits", return_value={
                "max_hw_sectors_kb": 512, "max_sectors_kb": 512}), patch("sys.stdout"):
            with self.assertRaisesRegex(ValueError, "600 KiB"):
                self.cli("burn", "--device", "/dev/sr0", "--burn-blank-gu90n-cdr")
            sg.return_value.io.assert_not_called()
        self.assertEqual(json.loads(self.log.read_text().splitlines()[-1])["event"], "stopped")

    def test_gangleri_sweep_and_recovery(self):
        sizes = ["--sizes", "64", "32", "16", "8", "4", "2", "1"]
        caps = {"max_hw_sectors_kb": 128, "max_sectors_kb": 128}
        with patch("mmc.SGDevice", return_value=self.dev), patch.object(self.dev, "close", create=True), \
                patch("characterize.limits", return_value=caps), patch("sys.stdout"), \
                patch("characterize.time.sleep"):
            self.cli("burn", "--device", "/dev/sr0", "--burn-blank-gu90n-cdr", *sizes)
            self.assertEqual(list(self.dev.store), [0, 71, 110, 133, 148, 159, 168])
            self.assertEqual(self.dev.nwa, 176)
            self.assertEqual(self.dev.trace.count(0x28), 35)
            self.assertEqual(self.dev.trace.count(0x2a), 7)
            self.assertEqual(max(map(len, self.dev.store.values())), 128 * 1024)
            self.dev.trace.clear()
            self.dev.writable = False
            self.log = self.log.with_name("verify.jsonl")
            self.cli("verify", "--device", "/dev/sr0", *sizes)
            self.assertEqual(self.dev.trace, [0x28] * 7)

    def test_no_fallback_or_oversize(self):
        for i, (hw, soft, sizes, needed) in enumerate([
                (128, 128, [], 600), (127, 128, ["--sizes", "64"], 128),
                (128, 127, ["--sizes", "64"], 128)]):
            self.log = self.log.with_name(f"guard{i}.jsonl")
            caps = {"max_hw_sectors_kb": hw, "max_sectors_kb": soft}
            with patch("mmc.SGDevice") as sg, patch("characterize.limits", return_value=caps), \
                    patch("sys.stdout"), self.assertRaisesRegex(ValueError, f"{needed} KiB"):
                self.cli("burn", "--device", "/dev/sr0", "--burn-blank-gu90n-cdr", *sizes)
            sg.return_value.io.assert_not_called()
