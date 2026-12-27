import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from itertools import islice

import full_disc as run
import sensitivity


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
