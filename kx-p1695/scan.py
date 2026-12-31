"""Recover one complete job from upright scans. No source data or manifest needed."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image, ImageOps
import zxingcpp

from codec import GRIDS, count, parse, recover_page, unpack
from impact import read_impact
from printer import MARKS, layout


def transform(gray, allow_clipped=False):
    """Locate four isolated square marks on a portrait page, allowing margins."""
    height, width = gray.shape
    if height <= width:
        raise ValueError("expected a portrait scan")
    scale = min(1, 1800 / width)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = small.shape
    _, ink = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    # Join horizontal streaks across a registration square if one pin is missing.
    gap = max(1, round(w / 570))
    ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((2*gap+1, 1), np.uint8))
    # Use only corners. Dense symbols can contain thousands of small contours.
    centers = []
    for right, bottom in [(0, 0), (1, 0), (1, 1), (0, 1)]:
        x0, y0 = (w - w//4)*right, (h - h//5)*bottom
        region = ink[y0:y0+h//5, x0:x0+w//4]
        contours, _ = cv2.findContours(region, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        for contour in contours:
            x, y, a, b = cv2.boundingRect(contour)
            # A scan can clip the lower edge of a square at the perforation.
            clipped = (allow_clipped and bottom and h - (y0+y+b) < .01*h
                       and .015*w < a < .027*w and .35*a <= b < .8*a)
            if not clipped and not (w*.010 < a < w*.035 and .65 < a/b < 1.55):
                continue
            if cv2.contourArea(contour) < .65*a*b:
                continue
            m = cv2.moments(contour)
            u, v = x0 + m["m10"]/m["m00"], y0 + m["m01"]/m["m00"]
            if clipped:
                v = y0 + y + (a-1)/2
            candidates.append(((u-w*right)**2+(v-h*bottom)**2, (u+.5)*width/w-.5,
                               (v+.5)*height/h-.5))
        if not candidates:
            raise ValueError("missing registration mark")
        centers.append(min(candidates)[1:])
    return cv2.getPerspectiveTransform(np.float32(MARKS), np.float32(centers))


def read_tile(tile):
    original = tile
    for attempt in range(3):
        if attempt:
            # Average the central 4x4 samples per module in our rectified grid.
            cells = original.reshape(58, 6, 58, 6)[:, 1:5, :, 1:5]
            # Retry with the darker portion of each module if a pin skipped a row.
            rows = cells.mean(axis=3)
            if attempt == 2:
                rows = np.sort(rows, axis=1)[:, :2]
            avg = rows.mean(axis=1).astype(np.uint8)
            _, binary = cv2.threshold(avg, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            tile = binary.repeat(4, 0).repeat(4, 1)
        result = zxingcpp.read_barcode(tile, formats=zxingcpp.DataMatrix, is_pure=bool(attempt))
        if result and result.valid:
            try:
                return parse(result.bytes)
            except ValueError:
                continue
    return None


# Each rectified module spans six pixels. Search up to half a module per
# axis, nearest first, excluding the center already tried by read_grid.
OFFSETS = sorted(((dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if dx or dy),
                 key=lambda pair: pair[0]**2 + pair[1]**2)


def sample(gray, matrix, cell, dx=0, dy=0):
    x, y, size = cell
    unit = size / 324
    tile_map = matrix @ np.array([[unit, 0, x + (dx + .5)*unit],
                                  [0, unit, y + (dy + .5)*unit], [0, 0, 1]])
    tile = cv2.warpPerspective(gray, tile_map, (324, 324),
                               flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    return read_tile(np.pad(tile, 12, constant_values=255))


def read_grid(gray, density, matrix):
    key, blocks = None, {}
    for pos, cell in enumerate(layout(density)):
        record = sample(gray, matrix, cell)
        if record is None:
            continue
        meta, index, block = record
        if meta[0] != density or (key and key != meta) or index != pos:
            raise ValueError("mixed page or wrong position, check orientation and density")
        key = meta
        blocks[index] = block
    return key, blocks


def read_page(gray, density, report=None):
    """Prefer the registered grid. Fill any gaps using CRC-checked symbol IDs."""
    if report is None:
        report = {}
    report["method"] = "grid"
    try:
        matrix = transform(gray)
    except ValueError as exc:
        matrix = None
        report["registration_error"] = str(exc)
        key, blocks = None, {}
    else:
        # Do not suppress page, position or density conflicts.
        key, blocks = read_grid(gray, density, matrix)
        if len(blocks) == count(density):
            return key, blocks

    report.update(method="grid+automatic" if blocks else "automatic", grid_decoded=len(blocks))
    # Give edge symbols a quiet background without altering the source scan.
    for margin in (40, 0):
        image = np.pad(gray, margin, constant_values=255) if margin else gray
        for result in zxingcpp.read_barcodes(image, formats=zxingcpp.DataMatrix):
            if not result.valid:
                continue
            try:
                meta, index, block = parse(result.bytes)
            except ValueError:
                continue  # Unrelated symbols or bad CRCs cannot supply a block.
            if meta[0] != density or (key is not None and meta != key):
                raise ValueError("mixed page or incorrect density in automatic detection")
            if index in blocks and blocks[index] != block:
                raise ValueError("conflicting blocks for the same symbol index")
            key = meta
            blocks[index] = block
        if len(blocks) == count(density):
            break
    if matrix is not None and len(blocks) < count(density):
        report["method"] += "+adaptive"
        report["adjustments"] = []
        for pos, cell in enumerate(layout(density)):
            if pos in blocks:
                continue
            for dx, dy in OFFSETS:
                record = sample(gray, matrix, cell, dx, dy)
                if record is None:
                    continue
                meta, index, block = record
                if meta[0] != density or (key is not None and key != meta) or index != pos:
                    raise ValueError("mixed page or wrong position during adaptive sampling")
                key = meta
                blocks[pos] = block
                report["adjustments"].append(dict(index=pos, dx=dx, dy=dy))
                break
    if density == 24 and len(blocks) < count(density):
        if matrix is None:
            try:
                matrix = transform(gray, allow_clipped=True)
                report["estimated_bottom_marks"] = True
            except ValueError:
                pass
        if matrix is not None:
            report["method"] += "+impact"
            report["impact_indices"] = []
            for pos, cell in enumerate(layout(density)):
                if pos in blocks:
                    continue
                record = read_impact(gray, matrix, cell)
                if record is None:
                    continue
                meta, index, block = record
                if meta[0] != density or (key is not None and key != meta) or index != pos:
                    raise ValueError("mixed page or wrong position during impact sampling")
                key = meta
                blocks[pos] = block
                report["impact_indices"].append(pos)
    if not blocks:
        raise ValueError("no valid symbols after detection")
    return key, blocks


def recover(paths, density, no_parity=False):
    pages = {}
    failed = False
    for path in paths:
        start = perf_counter()
        report = dict(file=str(path), expected=count(density), decoded=0)
        try:
            with Image.open(path) as source:
                if getattr(source, "n_frames", 1) != 1:
                    raise ValueError("export each sheet as a separate image")
                gray = np.asarray(ImageOps.exif_transpose(source).convert("L"))
            key, blocks = read_page(gray, density, report)
            missing = sorted(set(range(count(density))) - blocks.keys())
            report.update(page=key[2], decoded=len(blocks), missing=missing)
            if key in pages:
                raise ValueError("duplicate page")
            if no_parity and missing:
                raise ValueError("missing symbols with parity disabled")
            pages[key] = recover_page(key, blocks)
        except (OSError, ValueError) as exc:
            report["error"] = str(exc)
            failed = True
        report["seconds"] = round(perf_counter() - start, 3)
        print(json.dumps(report), flush=True)
    if failed:
        raise ValueError("one or more pages failed")
    return unpack(pages)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("density", type=int, choices=GRIDS)
    parser.add_argument("output", type=Path)
    parser.add_argument("scans", nargs="+", type=Path)
    parser.add_argument("--no-parity", action="store_true")
    args = parser.parse_args()
    try:
        result = recover(args.scans, args.density, args.no_parity)
        with args.output.open("xb") as stream:
            stream.write(result)
        print(json.dumps(dict(bytes=len(result), sha256=hashlib.sha256(result).hexdigest())))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Recovery failed: {exc}\n")
