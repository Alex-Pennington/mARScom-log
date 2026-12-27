"""KX-P1695 Epson FX-1050 mode. Generate files only, never open the printer."""
import hashlib
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from codec import GRIDS, symbol, parse

WIDTH, HEIGHT = 1152, 760  # 144 horizontal dpi, 72 vertical dpi
# Coordinates in physical 1/72 inch units
MARKS = [(12, 12), (564, 12), (564, 748), (12, 748)]
INIT = b"\x1b@\x1bC\x00\x0b\x1bU\x01\x1bA\x08"
BAND = b"\x1b*\x07" + struct.pack("<H", WIDTH)


def layout(density):
    cols, rows = GRIDS[density]
    size = 54 * 72 // density
    for r in range(rows):
        for c in range(cols):
            yield ((WIDTH // 2 - cols * size) // 2 + c * size,
                   (HEIGHT - rows * size) // 2 + r * size, size)


def render(frames, raw):
    (density, _, page, total), _, _ = parse(frames[0])
    label = Image.new("L", (WIDTH // 2, HEIGHT))
    draw = ImageDraw.Draw(label)
    font = ImageFont.load_default(size=12)
    for x, y in MARKS:
        draw.rectangle((x-6, y-6, x+5, y+5), fill=255)
    title = f"mARScom   GENERAL 01    KX-P1695    {density} modules/in    Page {page}/{total}    IDs 0-{len(frames)-1}"
    for y, text in [(12, title), (748, "SHA256 " + hashlib.sha256(raw).hexdigest())]:
        draw.text((288, y), text, font=font, anchor="mm", fill=255)
    dots = (np.array(label) >= 112).astype(np.uint8).repeat(2, axis=1)
    for (x, y, size), frame in zip(layout(density), frames, strict=True):
        module = 72 // density
        matrix = np.pad(symbol(frame), 1)
        dots[y:y+size, x*2:(x+size)*2] = matrix.repeat(module, 0).repeat(2*module, 1)
    return dots


def commands(dots):
    job = bytearray()
    for y in range(0, HEIGHT, 8):
        if y:
            job.extend(b"\r\n")
        job.extend(BAND)
        job.extend(np.packbits(dots[y:y+8], axis=0).tobytes())
    job.extend(b"\r\x0c")
    return bytes(job)


def replay(job):
    """Read a complete binary stream back, including embedded CR, FF and ESC bytes."""
    if not job.startswith(INIT):
        raise ValueError("invalid printer initialization")
    offset = len(INIT)
    while offset < len(job):
        bands = []
        for y in range(0, HEIGHT, 8):
            if job[offset:offset+3] != b"\x1b*\x07":
                raise ValueError("missing mode 7 band")
            width = int.from_bytes(job[offset+3:offset+5], "little")
            if width != WIDTH:
                raise ValueError("wrong band width")
            offset += 5
            band = np.frombuffer(job, dtype=np.uint8, count=width, offset=offset)
            bands.append(np.unpackbits(band[None, :], axis=0))
            offset += width
            expected = b"\r\n" if y + 8 < HEIGHT else b"\r\x0c"
            if job[offset:offset+2] != expected:
                raise ValueError("invalid feed")
            offset += 2
        yield np.vstack(bands)


def preview(dots, dpi):
    # Model rectangular address cells only. Mechanical effects require physical tests.
    page = Image.fromarray(255 - dots * 255)
    return page.resize((8*dpi, round(HEIGHT*dpi/72)), Image.Resampling.NEAREST)
