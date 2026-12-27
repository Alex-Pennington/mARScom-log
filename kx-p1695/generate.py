"""Build a three-sheet screening job per density, or a full month per density."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np

from codec import GRIDS, frames, traffic
from printer import INIT, commands, render, replay, preview


def generate(dest, full=False):
    dest.mkdir(parents=True, exist_ok=False)
    month = traffic()
    raw = month if full else month[:3 * 7072]
    report = dict(days=len(raw)//7072, original_bytes=len(raw),
                  zlib_bytes=len(zlib.compress(raw, 9)), sha256=hashlib.sha256(raw).hexdigest(),
                  jobs={})
    for density in GRIDS:
        folder = dest / str(density)
        folder.mkdir()
        raster = [render(page, raw) for page in frames(raw, density, screening=not full)]
        path = folder / "job.prn"
        path.write_bytes(INIT + b"".join(map(commands, raster)))
        parsed = list(replay(path.read_bytes()))
        for number, (reference, dots) in enumerate(zip(raster, parsed, strict=True), 1):
            if not np.array_equal(reference, dots):
                raise ValueError("printer stream mismatch")
            preview(dots, 300).save(folder / f"page-{number:02}.png", dpi=(300, 300))
        report["jobs"][density] = dict(pages=len(parsed), bytes=path.stat().st_size,
                                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (dest / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    print(json.dumps(generate(args.destination, args.full), indent=2))
