#!/usr/bin/env python3
"""Forensic export of aligned mARScom batches from raw ISO files with damaged directories."""

import argparse
import mmap
import sys
from pathlib import Path

import journal as j


def scan(paths, output, tip):
    previous = None
    total = 0
    for volume, path in enumerate(paths, 1):
        j.require(path.is_file() and path.stat().st_size > 0, "Use a regular, nonempty image file")
        found = 0
        with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as image:
            pos = 0
            while True:
                start = image.find(j.MAGIC, pos)
                if start < 0:
                    break
                pos = start + 1
                if start % 2048:
                    continue
                # Headers and rows are canonical fixed sizes. Do not trust a length from disk.
                import json

                h = json.loads(image[start + len(j.MAGIC) : start + j.HEADER].decode("ascii"))
                j.require(
                    isinstance(h, dict)
                    and type(h.get("count")) is int
                    and 1 <= h["count"] <= j.LIMIT,
                    "Damaged batch header",
                )
                end = start + j.HEADER + h["count"] * j.WIDTH
                blob = image[start:end]
                meta = j.parse(blob)
                j.require(meta["volume"] == volume, "Wrong volume")
                j.follows(previous, meta)
                rows = b"".join(text + b"\n" for _, _, text in j.records(meta, blob))
                output.write(rows)
                total += meta["count"]
                previous = meta
                found += 1
                pos = end
        j.require(found, "No aligned batches on volume " + str(volume))
    print("Scanned", total, "rows. Last digest", previous["digest"], file=sys.stderr)
    if not tip:
        print("No trusted tip supplied. Treat as a partial export only.", file=sys.stderr)
        return 2
    j.require(previous["digest"] == tip, "Known tip missing or mismatched")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, nargs="+")
    parser.add_argument("--tip", help="Last digest from an independent record")
    args = parser.parse_args()
    try:
        sys.exit(scan(args.images, sys.stdout.buffer, args.tip))
    except (ValueError, OSError) as e:
        print("Partial export only:", e, file=sys.stderr)
        sys.exit(1)
