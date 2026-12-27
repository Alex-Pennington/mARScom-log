"""Descending variable-packet experiment. Simulation never opens a device."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from emulator import OpticalEmulator
from journal import require, utc
import mmc
from packets import LINK, SECTOR

SIZES = (300, 256, 128, 64, 32, 16, 8, 4, 2, 1)


class CharacterDrive(mmc.Drive):
    widths = SIZES


def pattern(start, width):
    data = bytearray()
    for i in range(width):
        tag = f"MARSCHAR1 start={start} width={width} index={i} lba={start+i}\n".encode()
        data.extend(tag + hashlib.shake_256(tag).digest(SECTOR - len(tag)))
    return bytes(data)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def geometry(sizes):
    pos = 0
    for width in sizes:
        yield pos, width
        pos += width + LINK


def check_plan(sizes):
    require(sizes and sizes[0] in (300, 64) and all(w in SIZES for w in sizes)
            and all(a > b for a, b in zip(sizes, sizes[1:])),
            "Start at 300 or 64 and descend strictly through supported sizes")


def traced(dev, event):
    drive = CharacterDrive(dev)

    def io(cdb, n=0, out=b""):
        event("command", cdb=cdb.hex(), requested=n, sent=len(out))
        start = time.monotonic()
        try:
            data = dev.io(cdb, n, out)
        except (ValueError, OSError) as exc:
            event("command_error", error=str(exc), elapsed_ms=round(1000*(time.monotonic()-start)))
            raise
        event("response", elapsed_ms=round(1000*(time.monotonic()-start)),
              received=len(data), raw=data.hex() if cdb[0] != 0x28 else None)
        return data

    drive.io = io
    return drive


def compare(drive, pos, width, phase, event):
    expected = pattern(pos, width)
    event("read", phase=phase, lba=pos, width=width)
    data = drive.read(pos, width)
    actual = digest(data)
    if data != expected or actual != digest(expected):
        offset = next((i for i, pair in enumerate(zip(data, expected))
                       if pair[0] != pair[1]), min(len(data), len(expected)))
        event("mismatch", first_byte=offset, sector=pos + offset // SECTOR,
              expected=digest(expected), actual=actual, length=len(data))
        raise ValueError(f"Readback mismatch at packet byte {offset}")
    event("verified", phase=phase, lba=pos, width=width, sha256=actual)


def run(dev, sizes, event, delay=0, verify_only=False):
    check_plan(sizes)
    drive = traced(dev, event)
    event("device", model=dev.model, firmware=dev.firmware)
    if verify_only:
        require(not dev.writable, "Verification requires a read-only handle")
        for pos, width in geometry(sizes):
            compare(drive, pos, width, "recovery", event)
        return
    require("GU90N" in dev.model.upper() and dev.firmware == "A1C3", "Unexpected writer")
    info = drive.info()
    require(info["incremental_current"] and LINK in info["link_sizes"], "Missing link support")
    drive.prepare()
    done = []
    for pos, width in geometry(sizes):
        before, free = drive.position()
        after = pos + width + LINK
        require(before == pos and free >= width + LINK, "Unexpected address or insufficient space")
        data = pattern(pos, width)
        event("intent", lba=pos, width=width, free=free, expected_nwa=after, sha256=digest(data))
        drive.write(pos, data)
        drive.sync()
        nwa, remaining = drive.position()
        event("position", nwa=nwa, free=remaining, consumed=free-remaining)
        require(nwa == after and free-remaining == width+LINK, "Unexpected track progression")
        compare(drive, pos, width, "immediate", event)
        if delay:
            time.sleep(delay)
        compare(drive, pos, width, "delayed" if delay else "repeat", event)
        for old_pos, old_width in done:
            compare(drive, old_pos, old_width, "after_append", event)
        done.append((pos, width))
        event("passed", width=width, nwa=nwa)


def limits(device):
    queue = Path("/sys/class/block") / Path(device).name / "queue"
    return {key: int((queue / key).read_text()) for key in
            ("max_hw_sectors_kb", "max_sectors_kb")}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=("simulate", "burn", "verify"))
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--sizes", type=int, nargs="+", default=SIZES,
                        help="Descending widths starting at 300 (default) or 64 sectors")
    parser.add_argument("--device")
    parser.add_argument("--burn-blank-gu90n-cdr", action="store_true")
    parser.add_argument("--delay", type=int, default=5, help="Seconds before second physical read")
    args = parser.parse_args()
    check_plan(args.sizes)
    burn = args.mode == "burn"
    require(burn == args.burn_blank_gu90n_cdr, "Only burn requires --burn-blank-gu90n-cdr")
    require((args.device is None) == (args.mode == "simulate"), "Specify device only for hardware")
    require(1 <= args.delay <= 600, "Delay must be 1 to 600 seconds")
    with args.log.open("x", encoding="utf8") as log:
        def event(kind, **fields):
            line = json.dumps(dict(time=utc(), event=kind, **fields))
            print(line, file=log, flush=True)
            os.fsync(log.fileno())
            if kind in ("passed", "complete", "stopped"):
                print(line, flush=True)

        event("start", mode=args.mode, sizes=args.sizes, pattern="MARSCHAR1",
              delay=args.delay if burn else 0)
        try:
            if args.mode == "simulate":
                dev = OpticalEmulator()
                dev.firmware = "A1C3"
                run(dev, args.sizes, event)
            else:
                with closing(mmc.SGDevice(args.device, burn)) as dev:
                    caps = limits(args.device)
                    required = max(args.sizes) * SECTOR // 1024
                    event("queue", required_kib=required, **caps)
                    require(min(caps.values()) >= required,
                            f"Queue below {required} KiB. Stop without splitting")
                    run(dev, args.sizes, event, args.delay, verify_only=not burn)
            event("complete", mode=args.mode, packets=len(args.sizes),
                  payload=sum(args.sizes), projected_nwa=sum(args.sizes)+LINK*len(args.sizes))
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            event("stopped", error=str(exc) or "Interrupted")
            raise


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"Stopped. Do not retry automatically. {exc}")
