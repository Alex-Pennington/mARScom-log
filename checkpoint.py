"""Adaptive checkpoint worker for mARScom file-backed CD-R models."""

import argparse
import json
import os
import signal
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import journal as j
import mars


def load(path):
    policy = json.loads(path.read_text())
    keys = {"critical_messages", "max_seconds", "max_payload_bytes", "telemetry", "immediate"}
    j.require(type(policy) is dict and set(policy) == keys, "Invalid policy keys")
    for key in ("critical_messages", "max_seconds", "max_payload_bytes"):
        j.require(
            type(policy[key]) is int and policy[key] > 0, "Expected positive integer for " + key
        )
    j.require(
        j.WIDTH <= policy["max_payload_bytes"] <= j.LIMIT * j.WIDTH
        and policy["max_payload_bytes"] % j.WIDTH == 0,
        "Use multiples of 128 for payload size",
    )
    for key in ("telemetry", "immediate"):
        j.require(
            type(policy[key]) is list
            and all(
                isinstance(x, str) and x.isascii() and x.isalnum() and x == x.upper()
                for x in policy[key]
            ),
            "Expected uppercase event tags",
        )
    j.require(set(policy["telemetry"]).isdisjoint(policy["immediate"]), "Overlapping tags")
    return policy


def tag(line):
    parts = line.decode("ascii").upper().split()
    if parts and parts[0].isdigit():
        parts = parts[1:]
    if parts[:1] == ["SYS"] and len(parts) > 1:
        parts = parts[1:]
    return parts[0] if parts else ""


def decide(c, s, policy, now, force=None):
    """Select a complete contiguous prefix. Age and forced commits include available traffic."""
    critical = 0
    limit = min(s["queued"], policy["max_payload_bytes"] // j.WIDTH)
    rows = c.execute(
        "select stamp,line from queue where seq>? order by seq limit ?", (s["committed"], limit)
    )
    aged = False
    for count, (stamp, line) in enumerate(rows, 1):
        if count == 1:
            oldest = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            aged = now - oldest.timestamp() >= policy["max_seconds"]
        event = tag(line)
        critical += event not in policy["telemetry"]
        if event in policy["immediate"]:
            return count, event.lower()
        if critical >= policy["critical_messages"]:
            return count, "critical"
        if count * j.WIDTH >= policy["max_payload_bytes"]:
            return count, "bytes"
    if limit and (force or aged):
        return limit, force or "age"
    return 0, None


def drain(c, base, policy, force=None, now=None, emit=print):
    j.require(base.suffix in (".pkt", ".iso"), "Use a .pkt or .iso target")
    # Snapshot the intake boundary so shutdown cannot chase a live producer forever.
    initial = mars.state(c)
    stop = initial["committed"] + initial["queued"]
    while True:
        s = mars.state(c)
        s["queued"] = max(0, stop - s["committed"])
        count, reason = decide(c, s, policy, time.time() if now is None else now, force)
        if not count:
            return
        volume = s["volume"] or 1
        rotate = bool(s["volume"] and mars.price(base)(count, False) > s["estimated_free_sectors"])
        if rotate:
            volume += 1
        target = base if volume == 1 else base.with_name(f"{base.stem}-{volume:04d}{base.suffix}")
        mars.commit(c, target, count, next_disc=rotate, expected_batch=s["batch"])
        done = mars.state(c)
        marker = f"MODEL VERIFIED VOL {volume:04d} CHECKPOINT {done['batch']:07d} THROUGH {done['committed']:012d}"
        emit(dict(marker=marker, reason=reason, path=str(target), **done))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spool", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("policy.json"))
    parser.add_argument("--n", type=int, help="Override critical message threshold")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true")
    mode.add_argument("--flush", action="store_true")
    args = parser.parse_args()
    policy = load(args.config)
    if args.n is not None:
        j.require(args.n > 0, "N must be positive")
        policy["critical_messages"] = args.n
    j.require(args.spool.is_file(), "Start mars.py log first")
    c = mars.spool(args.spool)

    def report(item):
        print(json.dumps(item), flush=True)

    if not args.watch:
        drain(c, args.target, policy, "operator" if args.flush else None, emit=report)
        return
    requests = set()
    signal.signal(signal.SIGUSR1, lambda *_: requests.add("operator"))
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: requests.add("shutdown"))
    while "shutdown" not in requests:
        force = None
        if "operator" in requests:
            requests.discard("operator")
            force = "operator"
        drain(c, args.target, policy, force, emit=report)
        time.sleep(0.5)
    drain(c, args.target, policy, "shutdown", emit=report)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(f"Checkpoint stopped: {exc}. Check the queue and medium before retry.")
