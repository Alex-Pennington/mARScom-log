"""mARScom CD-R bench format 1. Independent of the drive and ISO software."""

import hashlib
import json
import re
import zlib
from datetime import datetime, timezone

MAGIC = b"MARSCD1 "
HEADER, WIDTH, LIMIT = 512, 128, 250000
ZERO = "0" * 64
CAPACITY = 359850  # Assumed 80 min, 75 frames/s, minus 150


# Model each appendable session and reserve 300 sectors for ISO structures,
# padding and track minimum. Use actual drive space as an additional limit.
def cost(rows, first):
    return (11400 if first else 6900) + 300 + (HEADER + rows * WIDTH + 2047) // 2048


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fields(seq, timestamp, text):
    require(
        1 <= seq <= 999999999999 and re.fullmatch(rb"[ -~]{0,80}", text),
        "Expected 0-80 printable ASCII columns",
    )
    prefix = f"{seq:012d} {timestamp} ".encode("ascii") + text.ljust(80)
    return prefix + (" %08X    \n" % zlib.crc32(prefix)).encode("ascii")


def filename(n):
    require(1 <= n <= 9999999, "Session number out of range")
    return f"B{n:07d}.MAR"


def header(meta):
    line = MAGIC + json.dumps(meta, sort_keys=True, separators=(",", ":")).encode("ascii")
    require(len(line) < HEADER, "Header overflow")
    return line.ljust(HEADER - 1) + b"\n"


def build(stream, volume, batch, first, previous, payload):
    require(len(payload) % WIDTH == 0 and 1 <= len(payload) // WIDTH <= LIMIT, "Invalid batch size")
    meta = dict(
        stream=stream,
        volume=volume,
        batch=batch,
        first=first,
        count=len(payload) // WIDTH,
        previous=previous,
        payload=sha(payload),
    )
    meta["check"] = sha(header(meta))
    return header(meta) + payload


def parse(blob):
    require(blob.startswith(MAGIC) and len(blob) >= HEADER, "Missing batch signature")
    meta = json.loads(blob[len(MAGIC) : HEADER].decode("ascii"))
    require(
        type(meta) is dict
        and set(meta)
        == set(["stream", "volume", "batch", "first", "count", "previous", "payload", "check"]),
        "Invalid header keys",
    )
    require(header(meta) == blob[:HEADER], "Malformed header")
    check = meta.pop("check")
    require(check == sha(header(meta)), "Header checksum mismatch")
    for key in ["volume", "batch", "first", "count"]:
        require(type(meta[key]) is int and meta[key] > 0, "Invalid " + key)
    for key, size in [("stream", 32), ("previous", 64), ("payload", 64)]:
        require(
            isinstance(meta[key], str) and re.fullmatch("[a-f0-9]{%d}" % size, meta[key]),
            "Invalid " + key,
        )
    require(
        meta["count"] <= LIMIT and meta["first"] + meta["count"] - 1 <= 999999999999, "Out of range"
    )
    require(len(blob) == HEADER + WIDTH * meta["count"], "Incomplete or oversized batch")
    require(sha(blob[HEADER:]) == meta["payload"], "Payload checksum mismatch")
    meta["digest"] = sha(blob)
    return meta


def records(meta, blob):
    last_time = None
    for i in range(meta["count"]):
        offset = HEADER + i * WIDTH
        row = blob[offset : offset + WIDTH]
        seq = meta["first"] + i
        stamp = row[13:33].decode("ascii")
        if stamp != last_time:
            require(stamp.endswith("Z") and len(stamp) == 20, "Bad UTC time")
            datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
            last_time = stamp
        text = row[34:114]
        require(fields(seq, stamp, text) == row, "Bad sequence or CRC at row " + str(seq))
        yield seq, stamp, text


def follows(previous, meta):
    if previous is None:
        require(
            meta["batch"] == 1
            and meta["first"] == 1
            and meta["volume"] == 1
            and meta["previous"] == ZERO,
            "Missing first batch or volume",
        )
    else:
        require(
            meta["stream"] == previous["stream"]
            and meta["batch"] == previous["batch"] + 1
            and meta["first"] == previous["first"] + previous["count"]
            and meta["previous"] == previous["digest"],
            "Gap, reordering or different journal",
        )
