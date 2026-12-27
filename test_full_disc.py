import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from itertools import islice

import full_disc as run
import sensitivity
import annual


class Lifetime(unittest.TestCase):
    def test_daily_counts(self):
        events = list(islice(run.traffic(run.DAY), 5137))
        self.assertEqual(events[-1], (86400, 0))
        self.assertEqual(sum(k for _, k in events[:-1]), 2640)

    def test_timer_and_size(self):
        t, rows = next(run.windows([(24, 12, 60)]))
        self.assertEqual((t, len(rows)), (3600, 73))
        t, rows = next(run.windows([(24, 120, 3600)]))
        self.assertEqual(len(rows), 256)
        self.assertLess(t, 3600)

    def test_compare_costs_and_real_writer(self):
        with patch.object(run.j, "CAPACITY", 11600), tempfile.TemporaryDirectory() as folder:
            cost = sensitivity.estimate(run.DAY)
            actual = run.simulate(Path(folder))
            self.assertTrue(actual["chain_verified"])
            for key in ("rows", "triggers", "remaining", "checkpoints", "rotation_seconds"):
                self.assertEqual(cost[key], actual[key])

    def test_annual_cutoff(self):
        below = annual.project(32)
        above = annual.project(33)
        self.assertLess(below["rotation_seconds"], annual.YEAR)
        self.assertFalse(below["fits_year"])
        self.assertGreater(above["rotation_seconds"], annual.YEAR)
        self.assertGreater(above["free_after_year_end_flush"], 0)
        self.assertTrue(above["fits_year"])
        self.assertEqual(run.POLICY["critical_messages"], 50)

    def test_flush_before_next_year(self):
        # Use a short synthetic year and a small
        # fixture to exercise a final packet crossing into the next year.
        windows = [(1, [(0, 0)]), (5, [(2, 0), (3, 1), (5, 0)])]
        with (
            patch.object(annual, "windows", return_value=iter(windows)),
            patch.object(annual, "YEAR", 5),
            patch.object(annual, "YEAR_ROWS", 3),
            patch.object(run.j, "CAPACITY", 11415),
        ):
            result = annual.project(1)
            self.assertEqual(result["free_after_year_end_flush"], -1)
            self.assertFalse(result["fits_year"])
