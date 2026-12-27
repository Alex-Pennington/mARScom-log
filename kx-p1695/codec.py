"""Fixed-size ECC200 symbols and a separate two-erasure code across each sheet."""
import hashlib
import random
import struct
import zlib

import numpy as np
from reedsolo import RSCodec

GRIDS = {24: (3, 4), 36: (5, 6), 72: (10, 13)}
HEADER = struct.Struct(">2sBB4sHH")
SHARD = 186
ECC = RSCodec(42, prim=0x12D, fcr=1)
MAGIC = b"K1"


def traffic():
    """30 days in chronological order. Each hour ends with a telemetry record."""
    rng = random.Random(1695)
    records = []
    for day in range(1, 31):
        seq = 0
        for hour in range(24):
            stamp = f"2026-06-{day:02} {hour:02}"
            for minute in ([5, 24, 44] if hour in (8, 16) else [7, 39]):
                seq += 1
                site = rng.randrange(1, 90)
                msg = rng.choice(["LINK ESTABLISHED", "REQUEST RELAY", "ACK RECEIVED",
                                  "SCHEDULE CONFIRMED", "POWER RESTORED", "ACK DELIVERED"])
                row = f"{stamp}:{minute:02}Z ID {day:02}-{seq:03} STN {site:03} {msg} REF {rng.randrange(100000):05}"
                records.append(row.ljust(79) + "\n")
            row = (f"{stamp}:59Z TEL MUF={rng.uniform(4, 30):05.2f}MHz "
                   f"SNR={rng.randrange(-15, 36):+03}dB NOISE={rng.randrange(-120, -80)}dBm "
                   f"BAT={rng.uniform(11, 14):05.2f}V TEMP={rng.uniform(-10, 35):+06.2f}C "
                   f"SEISMIC={rng.random():.4f}mm/s")
            records.append(row.ljust(127) + "\n")
    return "".join(records).encode("ascii")


def count(density):
    cols, rows = GRIDS[density]
    return cols * rows


def parity(n, shards, missing=()):
    # Each byte position is its own shortened Reed-Solomon codeword.
    rs = RSCodec(2, nsize=n)
    columns = np.frombuffer(b"".join(shards), np.uint8).reshape(-1, SHARD).T
    if missing:
        result = [rs.decode(col.tobytes(), erase_pos=list(missing), only_erasures=True)[1]
                  for col in columns]
    else:
        result = [rs.encode(col.tobytes()) for col in columns]
    return [bytes(row) for row in zip(*result)]


def frames(raw, density, screening=False):
    n = count(density)
    capacity = SHARD * (n - 2)
    digest = hashlib.sha256(raw).digest()
    body = struct.pack(">I", len(raw)) + digest + zlib.compress(raw, 9)
    total = (len(body) + capacity - 1) // capacity
    if screening and total > 3:
        raise ValueError("screening sample exceeds three sheets")
    if screening:
        total = 3
    # Fill every position, including unused space on the last sheet.
    body += hashlib.shake_256(digest).digest(total * capacity - len(body))
    for page in range(1, total + 1):
        data = body[(page - 1) * capacity:page * capacity]
        blocks = parity(n, [data[i:i + SHARD] for i in range(0, capacity, SHARD)])
        symbols = []
        for i, block in enumerate(blocks):
            head = HEADER.pack(MAGIC, density, i, digest[:4], page, total)
            symbols.append(head + struct.pack(">I", zlib.crc32(head + block)) + block)
        yield symbols


def parse(frame):
    if len(frame) != 202 or zlib.crc32(frame[:12] + frame[16:]) != int.from_bytes(frame[12:16], "big"):
        raise ValueError("invalid length or CRC")
    magic, density, i, tag, page, total = HEADER.unpack(frame[:12])
    if magic != MAGIC or density not in GRIDS or i >= count(density) or not 1 <= page <= total:
        raise ValueError("invalid header")
    return (density, tag, page, total), i, frame[16:]


def recover_page(key, blocks):
    n = count(key[0])
    missing = sorted(set(range(n)) - blocks.keys())
    if len(missing) > 2:
        raise ValueError(f"too many missing symbols: {missing}")
    filled = [blocks.get(i, bytes(SHARD)) for i in range(n)]
    if missing:
        filled = parity(n, filled, missing)
    if parity(n, filled[:-2]) != filled:
        raise ValueError("parity mismatch")
    return b"".join(filled[:-2])


def unpack(pages):
    if not pages:
        raise ValueError("no pages")
    d, tag, _, total = next(iter(pages))
    if set(pages) != {(d, tag, p, total) for p in range(1, total + 1)}:
        raise ValueError("mixed or incomplete page set")
    body = b"".join(pages[d, tag, p, total] for p in range(1, total + 1))
    length, digest = struct.unpack(">I32s", body[:36])
    if digest[:4] != tag or length > 212160:
        raise ValueError("invalid test stream")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(body[36:], length + 1)
    if not decoder.eof or len(raw) != length or hashlib.sha256(raw).digest() != digest:
        raise ValueError("failed stream verification")
    if decoder.unused_data != hashlib.shake_256(digest).digest(len(decoder.unused_data)):
        raise ValueError("damaged filler")
    return raw


def placement():
    """ECC200 Utah placement for the 48 by 48 data area. No special corners at this size."""
    grid = np.full((48, 48), -1, int)
    r, c, bit = 4, 0, 0
    while r < 48 or c < 48:
        for dr, dc in [(-2, 2), (2, -2)]:
            while True:
                if 0 <= r < 48 and 0 <= c < 48 and grid[r, c] < 0:
                    for y, x in ((-2,-2), (-2,-1), (-1,-2), (-1,-1), (-1,0),
                                 (0,-2), (0,-1), (0,0)):
                        a, b = r + y, c + x
                        grid[a % 48, b % 48] = bit
                        bit += 1
                r += dr
                c += dc
                if not (r >= 0 and c < 48 if dr < 0 else r < 48 and c >= 0):
                    break
            r, c = (r + 1, c + 3) if dr < 0 else (r + 3, c + 1)
    assert np.array_equal(np.sort(grid.ravel()), np.arange(2304))
    return grid


PLACEMENT = placement()


def symbol(frame):
    """Encode exactly one Base 256 segment. Automatic mode switching could exceed 52x52."""
    if len(frame) != 202:
        raise ValueError("expected 202 bytes")
    data = bytes([231] + [(v + (149 * i % 255) + 1) % 256
                          for i, v in enumerate(bytes([202]) + frame, 2)])
    words = np.empty(288, np.uint8)
    for i in range(2):
        words[i::2] = ECC.encode(data[i::2])
    bits = np.unpackbits(words)[PLACEMENT]
    out = np.zeros((52, 52), np.uint8)
    for y in (0, 26):
        for x in (0, 26):
            region = out[y:y+26, x:x+26]
            region[:, 0] = region[-1, :] = 1
            region[0, ::2] = region[1::2, -1] = 1
            a, b = y // 26 * 24, x // 26 * 24
            region[1:-1, 1:-1] = bits[a:a+24, b:b+24]
    return out
