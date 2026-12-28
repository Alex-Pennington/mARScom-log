"""Physical scan regression and checks for automatic detection without a grid."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from codec import frames, parse, traffic
from scan import read_page, recover


class TestFallback(unittest.TestCase):
    def test_original_munin_scan(self):
        results = Path(__file__).parent / "brother/results"
        scans = results / "scans/300dpi"
        paths = [scans / "first-placement/page-1.png", scans / "page-2.png", scans / "page-3.png"]
        for strict in (True, False):
            with self.subTest(no_parity=strict), redirect_stdout(StringIO()) as log:
                raw = recover(paths, 36, no_parity=strict)
                self.assertEqual(raw, traffic()[:21216])
                self.assertEqual(raw, (results / "recovered.txt").read_bytes())
                reports = [json.loads(line) for line in log.getvalue().splitlines()]
                self.assertEqual([r["method"] for r in reports], ["automatic", "grid", "grid"])
                self.assertEqual(reports[0]["registration_error"], "missing registration mark")
                self.assertEqual([r["decoded"] for r in reports], [30, 30, 30])

    def test_partial_grid_and_invalid_symbols(self):
        page = next(frames(traffic()[:21216], 36, screening=True))
        key, index, block = parse(page[0])
        bad = bytearray(page[1])
        bad[-1] ^= 1
        hits = [SimpleNamespace(valid=True, bytes=f) for f in (page[0], bytes(bad), page[2])]
        report = {}
        with patch("scan.transform"), patch("scan.read_grid", return_value=(key, {index: block})), \
                patch("scan.zxingcpp.read_barcodes", return_value=hits):
            meta, blocks = read_page(np.zeros((5, 5), np.uint8), 36, report)
        self.assertEqual(report["method"], "grid+automatic")
        self.assertEqual(key, meta)
        self.assertEqual(blocks, {0: block, 2: parse(page[2])[2]})

    def test_reject_inconsistent_symbols(self):
        first, second, _ = frames(traffic()[:21216], 36, screening=True)
        for other in (second[1], next(frames(b"other", 36))[1], next(frames(b"other", 24))[0]):
            hits = [SimpleNamespace(valid=True, bytes=f) for f in (first[0], other)]
            with patch("scan.zxingcpp.read_barcodes", return_value=hits):
                with self.assertRaisesRegex(ValueError, "mixed page"):
                    read_page(np.zeros((5, 5), np.uint8), 36)

    def test_reject_conflicting_index(self):
        key, index, block = parse(next(frames(b"sample", 36))[0])
        hits = [SimpleNamespace(valid=True, bytes=b"mock")] * 2
        with patch("scan.zxingcpp.read_barcodes", return_value=hits), \
                patch("scan.parse", side_effect=[(key, index, block), (key, index, bytes(186))]):
            with self.assertRaisesRegex(ValueError, "conflicting blocks"):
                read_page(np.zeros((5, 5), np.uint8), 36)
