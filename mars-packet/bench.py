#!/usr/bin/env python3
"""Optical bench only. Survey and read are read-only. Trial consumes a blank GU90N CD-R."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import time
import tempfile
import shutil

import journal as j
from mmc import Drive, SGDevice, settings
import packets as p


def survey(d):
    print(json.dumps(d.info(), indent=2))
    for name, fn in [("write_page", lambda: settings(d.sense())), ("invisible_track", d.track)]:
        try:
            print(json.dumps({name: fn()}))
        except (OSError, ValueError) as exc:
            print("Optional query unavailable:", exc, file=sys.stderr)
    print("Read-only survey. Only an actual trial can establish packet support.", file=sys.stderr)


def trial(d, count, width, pause, path):
    j.require(
        2 <= count <= 64 and width in p.WIDTHS and 0 <= pause <= 600, "Invalid bench dimensions"
    )
    with path.open("x", encoding="ascii") as log:
        d.prepare()
        stream = p.uuid.uuid4().hex
        previous = None
        for n in range(1, count + 1):
            if n > 1:
                time.sleep(pause)
            row = f"MARSCOM BENCH {n:04d} CD-R PACKET TEST".encode().ljust(80)
            previous, receipt = p.send(d, [(j.utc(), row)], stream, previous, width)
            line = json.dumps(receipt)
            print(line, file=log, flush=True)
            os.fsync(log.fileno())
            print(line, flush=True)
    print("Readback completed. Track and session closure were not requested.", file=sys.stderr)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for action in ("survey", "read", "trial"):
        sub = commands.add_parser(action)
        sub.add_argument("device")
        if action != "survey":
            sub.add_argument("--width", type=int, choices=p.WIDTHS, default=1)
            sub.add_argument("--count", type=int, default=2)
        if action == "trial":
            sub.add_argument("--burn-blank-gu90n-cdr", action="store_true", required=True)
            sub.add_argument("--receipts", type=Path, required=True)
            sub.add_argument("--pause", type=int, default=5)
        elif action == "read":
            sub.add_argument("--tip")
    a = parser.parse_args()
    with closing(SGDevice(a.device, a.cmd == "trial")) as dev:
        d = Drive(dev)
        if a.cmd == "survey":
            survey(d)
        elif a.cmd == "trial":
            trial(d, a.count, a.width, a.pause, a.receipts)
        else:
            j.require(1 <= a.count <= 64, "Read 1 to 64 bench packets")
            with tempfile.TemporaryFile() as out:
                last = p.scan(d, a.width, 0, a.count, out, a.tip)
                out.seek(0)
                shutil.copyfileobj(out, sys.stdout.buffer)
            print(json.dumps(p.summary(last)), file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"Stopped. Do not blindly retry. {exc}")
