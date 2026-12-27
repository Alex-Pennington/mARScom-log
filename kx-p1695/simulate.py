"""Repeatable software experiments. All input rasters come from the printer stream."""
import argparse
import csv
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from reedsolo import ReedSolomonError

from codec import GRIDS, count, recover_page, traffic, unpack
from printer import replay, layout
from scan import read_page


def strikes(dots):
    # At 720 dpi the pin centers are spaced 5 by 10 pixels.
    sheet = np.zeros((dots.shape[0]*10, dots.shape[1]*5), np.uint8)
    sheet[5::10, 2::5] = dots * 220
    yy, xx = np.ogrid[-4:5, -4:5]
    disk = (xx**2 + yy**2 <= (720*.15/25.4)**2).astype(np.uint8)
    cv2.dilate(sheet, disk, dst=sheet)
    return 255 - sheet


def scans(dots, density):
    sheet = strikes(dots)
    for dpi in (600, 300):
        gray = cv2.resize(sheet, (8*dpi, round(dpi*760/72)), interpolation=cv2.INTER_AREA)
        gray = cv2.GaussianBlur(gray, (0, 0), dpi/400)
        yield f"gray{dpi}", gray
    yield "mono300", cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)[1]
    blurred = cv2.GaussianBlur(gray, (0, 0), 1.4)
    yield "copy", cv2.threshold(blurred, 145, 255, cv2.THRESH_BINARY)[1]
    h, w = gray.shape
    matrix = cv2.getPerspectiveTransform(
        np.float32([[0, 0], [w, 0], [w, h], [0, h]]),
        np.float32([[110, 45], [w-180, 140], [w-35, h-60], [40, h-160]]))
    camera = cv2.warpPerspective(gray, matrix, (w, h), borderValue=255)
    encoded = cv2.imencode(".jpg", camera, [cv2.IMWRITE_JPEG_QUALITY, 75])[1]
    yield "perspective", cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)
    damaged = gray.copy()
    for i, (x, y, size) in enumerate(list(layout(density))[:3], 1):
        damaged[round(y*h/760):round((y+size)*h/760),
                round(x*w/576):round((x+size)*w/576)] = 255
        yield f"erase{i}", damaged
    broken = dots.copy()
    broken[4::8] = 0
    faded = cv2.resize(strikes(broken), (w, h), interpolation=cv2.INTER_AREA)
    yield "pin5out", cv2.GaussianBlur(faded, (0, 0), .75)


def evaluate(source):
    expected = traffic()[:3*7072]
    for density in GRIDS:
        jobs = {}
        for page, dots in enumerate(replay((source / str(density) / "job.prn").read_bytes()), 1):
            for name, gray in scans(dots, density):
                pages, reports = jobs.setdefault(name, ({}, []))
                start = perf_counter()
                row = dict(density=density, case=name, page=page, symbols=count(density),
                           decoded=0, missing="", error="")
                try:
                    key, blocks = read_page(gray, density)
                    row["decoded"] = len(blocks)
                    row["missing"] = " ".join(map(str, sorted(set(range(count(density))) - blocks.keys())))
                    if key[2:] != (page, 3):
                        raise ValueError("incorrect page number")
                    pages[key] = recover_page(key, blocks)
                except (ValueError, ReedSolomonError) as exc:
                    row["error"] = str(exc)
                row["seconds"] = round(perf_counter() - start, 3)
                reports.append(row)
        if not jobs:
            raise ValueError("empty printer job")
        for name, (pages, reports) in jobs.items():
            if len(reports) != 3:
                raise ValueError("use a three-page screening job")
            verified = len(pages) == 3
            if verified and unpack(pages) != expected:
                raise ValueError("wrong recovered traffic")
            print(density, name, sum(row["decoded"] for row in reports), "/", count(density)*3,
                  "pages", len(pages), "verified", verified, flush=True)
            for row in reports:
                yield dict(row, job_verified=verified)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    with args.csv.open("x", newline="") as stream:
        rows = iter(evaluate(args.screen))
        first = next(rows)
        writer = csv.DictWriter(stream, fieldnames=list(first), lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)
