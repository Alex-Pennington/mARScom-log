"""Recover striped 24 MPI prints using the known 52x52 ECC200 geometry."""
import cv2
import numpy as np
import zxingcpp

from codec import parse


def finder_pattern():
    """Four 26x26 regions. NaN marks all unknown data and correction bits."""
    pattern = np.full((52, 52), np.nan)
    alternating = np.arange(52) % 2
    for start in (0, 26):
        pattern[:, start] = 1
        pattern[:, start + 25] = alternating
        pattern[start, :] = 1 - alternating
        pattern[start + 25, :] = 1
    return pattern


PATTERN = finder_pattern()
FIXED = np.isfinite(PATTERN)
# Eight samples per printer dot vertically, three dots per module.
MODULE = 24
# Two extra modules of travel plus the printed one-module quiet zone.
CENTERS = (3 * MODULE + MODULE // 2) + MODULE * np.arange(52)


def track_rows(signal):
    """Choose one vertical displacement per row using contrast and fixed borders."""
    offsets = np.arange(-46, 47, 2)
    positions = CENTERS[:, None] + offsets
    samples = signal[positions]
    low, high = np.percentile(signal, [10, 90])
    if high - low < 1:
        return None
    ink = np.clip((samples - low) / (high - low), 0, 1)
    error = np.nanmean((ink - PATTERN[:, None, :]) ** 2, axis=2)
    score = 3 * ink.std(axis=2) - 2 * error

    # Dynamic programming keeps adjacent rows in order while allowing feed
    # jumps. A half-module change costs roughly half a high-contrast row.
    delta = offsets[:, None] - offsets
    penalty = .8 * (delta / (MODULE / 2)) ** 2
    penalty[np.abs(delta) >= MODULE] = np.inf
    cost = score[0]
    previous = []
    for row in score[1:]:
        choices = cost[None, :] - penalty
        previous.append(choices.argmax(axis=1))
        cost = row + choices.max(axis=1)
    path = [cost.argmax()]
    for step in reversed(previous):
        path.append(step[path[-1]])
    return samples[np.arange(52), path[::-1]]


def read_impact(gray, matrix, cell):
    """Retry a single registered cell. Only restore invariant border modules."""
    x, y, size = cell
    unit = size / (54 * MODULE)
    pad = 2 * MODULE
    origin = (.5 - pad) * unit
    mapping = matrix @ np.array([[unit, 0, x + origin], [0, unit, y + origin], [0, 0, 1]])
    side = 54 * MODULE + 2 * pad
    tile = cv2.warpPerspective(gray, mapping, (side, side), borderValue=255,
                               flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    # Average pin streaks within a module before tracking the paper feed.
    ink = cv2.blur(255 - tile, (14, 5))
    for dx in (0, -4, 4, -8, 8):
        signal = cv2.blur(ink[:, CENTERS + dx].astype(float), (1, 14))
        values = track_rows(signal)
        if values is None:
            continue
        threshold, _ = cv2.threshold(values.astype(np.uint8), 0, 255, cv2.THRESH_OTSU)
        local = np.percentile(values, [10, 90], axis=1).mean(axis=0)[:, None]
        for cutoff in (threshold, local):
            bits = values > cutoff
            bits[FIXED] = PATTERN[FIXED]
            image = np.where(np.pad(bits, 2), 0, 255).astype(np.uint8)
            result = zxingcpp.read_barcode(image.repeat(4, 0).repeat(4, 1),
                                           formats=zxingcpp.DataMatrix, is_pure=True)
            if result and result.valid:
                try:
                    return parse(result.bytes)
                except ValueError:
                    continue
    return None
