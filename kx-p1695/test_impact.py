"""Regression tests for the Panasonic 24 MPI fallback."""
from pathlib import Path
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from codec import frames, parse, recover_page, symbol, traffic, unpack
from impact import FIXED, PATTERN
from scan import read_page


class TestImpact(unittest.TestCase):
    def test_only_fixed_borders(self):
        self.assertEqual(np.count_nonzero(~FIXED), 48 * 48)
        for frame in next(frames(b"independent", 24)):
            np.testing.assert_array_equal(symbol(frame)[FIXED] > 0, PATTERN[FIXED])

    def test_thirdi_first_page(self):
        scans = Path(__file__).parent / "panasonic/results-24mpi/scans/600dpi"
        first = next(frames(traffic()[:21216], 24, screening=True))
        expected = {i: parse(frame)[2] for i, frame in enumerate(first)}
        for attempt in (1, 2, 3):
            with self.subTest(attempt=attempt):
                report = {}
                path = scans / f"attempt-{attempt}-page-1.png"
                gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
                key, blocks = read_page(gray, 24, report)
                self.assertEqual(key, parse(first[0])[0])
                self.assertEqual(blocks, expected)
                self.assertEqual(report["impact_indices"], list(range(12)))
                self.assertEqual(report.get("estimated_bottom_marks", False), attempt == 1)
                page = recover_page(key, blocks)
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    unpack({key: page})

    def test_impact_rejects_mismatched_symbols(self):
        first, second, _ = frames(traffic()[:21216], 24, screening=True)
        key, _, data = parse(first[0])
        for other in (first[2], second[1], next(frames(b"other", 36))[1]):
            with patch("scan.transform"), patch("scan.read_grid", return_value=(key, {0: data})), \
                    patch("scan.zxingcpp.read_barcodes", return_value=[]), \
                    patch("scan.sample", return_value=None), \
                    patch("scan.read_impact", return_value=parse(other)):
                with self.assertRaisesRegex(ValueError, "wrong position during impact"):
                    read_page(np.zeros((5, 5), np.uint8), 24)
