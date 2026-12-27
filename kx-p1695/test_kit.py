"""Run with python -m unittest -v from the kit directory."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import itertools
import unittest

import numpy as np
from PIL import Image

from codec import GRIDS, count, frames, parse, recover_page, traffic, unpack
from generate import generate
from printer import replay
from scan import recover


class TestKit(unittest.TestCase):
    def test_traffic(self):
        raw = traffic()
        self.assertEqual(len(raw), 212160)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "8fe7eb4dd56d474afcb533ed20c84455eba5bb1d5b1b84894bfd1939c83fd864")
        for day in range(30):
            rows = raw[day*7072:(day+1)*7072].splitlines(keepends=True)
            self.assertEqual([len(row) for row in rows].count(80), 50)
            self.assertEqual([len(row) for row in rows].count(128), 24)

    def test_all_pairs_small_and_extremes_large(self):
        for d in GRIDS:
            page = next(frames(traffic(), d))
            key = parse(page[0])[0]
            blocks = {i: parse(s)[2] for i, s in enumerate(page)}
            data = b"".join(s[16:] for s in page[:-2])
            n = count(d)
            indices = range(n) if d == 24 else (0, 1, n//2, n-3, n-2, n-1)
            for pair in itertools.combinations(indices, 2):
                remaining = {i: b for i, b in blocks.items() if i not in pair}
                self.assertEqual(recover_page(key, remaining), data)
            with self.assertRaisesRegex(ValueError, "too many"):
                recover_page(key, {i: b for i, b in blocks.items() if i > 2})

    def test_tampering(self):
        pages = {}
        for page in frames(traffic()[:21216], 24, screening=True):
            key = parse(page[0])[0]
            blocks = {i: parse(s)[2] for i, s in enumerate(page)}
            pages[key] = recover_page(key, blocks)
        for offset in (0, 5, 13, 90, 201):
            bad = bytearray(page[0])
            bad[offset] ^= 1
            with self.assertRaises(ValueError):
                parse(bad)
        blocks[0] = bytes(186)
        with self.assertRaisesRegex(ValueError, "parity"):
            recover_page(key, blocks)
        first = next(iter(pages))
        for k, pos in [(first, 12), (key, -1)]:
            bad = bytearray(pages[k])
            bad[pos] ^= 1
            with self.assertRaises(ValueError):
                unpack({**pages, k: bytes(bad)})
        pages.pop(key)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            unpack(pages)

    def test_printer_and_independent_scan(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            target = Path(tmp) / "jobs"
            generate(target)
            for d in GRIDS:
                folder = target / str(d)
                stream = (folder / "job.prn").read_bytes()
                self.assertEqual(len(stream), 330327)
                self.assertEqual(len(list(replay(stream))), 3)
                with self.assertRaises(ValueError):
                    list(replay(stream[:-1]))
                paths = sorted(folder.glob("*.png"), reverse=True)
                self.assertEqual(recover(paths, d, True), traffic()[:21216])
            with self.assertRaises(ValueError):
                recover(paths[:2], 72)
            with self.assertRaises(ValueError):
                recover(paths + paths[:1], 72)
            with self.assertRaises(ValueError):
                recover(paths, 36)

    def test_erased_png(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            target = Path(tmp) / "screen"
            generate(target)
            files = sorted((target / "24").glob("*.png"))
            with Image.open(files[0]) as im:
                pixels = np.array(im)
            pixels[235:905, 190:860] = 255
            Image.fromarray(pixels).save(files[0])
            with self.assertRaises(ValueError):
                recover(files, 24, True)
            self.assertEqual(recover(files, 24), traffic()[:21216])

    def test_full_month(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            target = Path(tmp) / "month"
            generate(target, full=True)
            for d in GRIDS:
                paths = list((target / str(d)).glob("*.png"))
                self.assertEqual(recover(paths, d, True), traffic())


if __name__ == "__main__":
    unittest.main()
