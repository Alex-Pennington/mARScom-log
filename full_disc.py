"""Full CD-R model run with virtual time and an independent source comparison."""

import argparse
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import time

import checkpoint as cp
import journal as j
import mars

# Hours, critical rows per hour, telemetry rows per hour. Synthetic, repeating daily.
DAY = [(8, 12, 60), (15, 120, 120), (1, 600, 360)]
START = 1767225600
POLICY = cp.load(Path(__file__).with_name("policy.json"))
POLICY["critical_messages"] = 50  # Fixed reference N, independent of local overrides.


def traffic(profile):
    events = []
    hour = 0
    for duration, critical, telemetry in profile:
        for _ in range(duration):
            for kind, rate in enumerate((critical, telemetry)):
                for i in range(rate):
                    events.append((hour * 3600 + i * 3600 // rate + kind, kind))
            hour += 1
    assert hour == 24 and events
    day = 0
    while True:
        for t, k in sorted(events):
            yield day * 86400 + t, k
        day += 1


def windows(profile, policy=POLICY):
    # Jump straight to each possible trigger and let checkpoint.drain validate it.
    pending = []
    count = 0
    for t, k in traffic(profile):
        if pending and t > pending[0][0] + policy["max_seconds"]:
            yield pending[0][0] + policy["max_seconds"], pending
            pending = []
            count = 0
        pending.append((t, k))
        count += k == 0
        if (
            count == policy["critical_messages"]
            or len(pending) * j.WIDTH >= policy["max_payload_bytes"]
            or t == pending[0][0] + policy["max_seconds"]
        ):
            yield t, pending
            pending = []
            count = 0


def simulate(folder, kind="pkt"):
    start = time.monotonic()
    base = folder / f"station.{kind}"
    source = hashlib.sha256()
    tags = Counter()
    reasons = Counter()
    tip = None
    total = 0
    with closing(mars.spool(folder / "station.db")) as c:
        # Synthetic bulk intake only. Preserve the real checkpoint writer and readback.
        c.execute("update identity set stream='1234567890abcdef1234567890abcdef'")
        c.commit()
        for t, events in windows(DAY):
            pending = []
            kinds = tags.copy()
            for offset, (sec, k) in enumerate(events, 1):
                seq = total + offset
                if k:
                    tag = ("ION", "SEI", "TEL")[(kinds["ION"] + kinds["SEI"] + kinds["TEL"]) % 3]
                else:
                    tag = ("RX", "TX", "ACK")[(kinds["RX"] + kinds["TX"] + kinds["ACK"]) % 3]
                kinds[tag] += 1
                stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(START + sec))
                line = f"{seq:012d} {tag} TEST {sec:09d}".encode().ljust(80)
                pending.append((stamp, line))
            with c:
                c.executemany("insert into queue(stamp,line) values(?,?)", pending)
            receipts = []
            cp.drain(c, base, POLICY, now=START + t, emit=receipts.append)
            if len(receipts) != 1 or receipts[0]["queued"]:
                raise RuntimeError("Event scheduler disagrees with checkpoint policy")
            r = receipts[0]
            if r["volume"] == 2:
                break
            tags = kinds
            reasons[r["reason"]] += 1
            total += len(events)
            source.update(b"".join(line + b"\n" for _, line in pending))
            tip = r
            last = t
            if r["batch"] % 2000 == 0:
                print(
                    r["batch"],
                    total,
                    t / 86400,
                    "days",
                    round(time.monotonic() - start, 1),
                    "seconds",
                    flush=True,
                )
    print("Rotated at", t, "seconds. Verifying disc one.", flush=True)
    recovered = hashlib.sha256()
    rows = 0
    for meta, blob in mars.batches([base]):
        recovered.update(
            b"".join(blob[i + 34 : i + 114] + b"\n" for i in range(j.HEADER, len(blob), j.WIDTH))
        )
        rows += meta["count"]
    j.require(
        meta["digest"] == tip["digest"] and source.digest() == recovered.digest() and rows == total,
        "Recovery mismatch",
    )
    second = folder / f"station-0002.{kind}"
    ext = mars.media(second).inventory(second)
    m = j.parse(mars.opt.read_blob(second, next(iter(ext.values()))))
    j.follows(meta, m)
    j.require(m["volume"] == 2 and m["digest"] == r["digest"], "Incorrect rollover")
    return dict(
        profile=DAY,
        policy=POLICY,
        rows=rows,
        tags=dict(tags),
        triggers=dict(reasons),
        model=kind,
        sessions_on_disc_one=1 if kind == "pkt" else tip["batch"],
        checkpoints=tip["batch"],
        remaining=tip["estimated_free_sectors"],
        last_checkpoint_seconds=last,
        rotation_seconds=t,
        rotation_days=t / 86400,
        second_disc_first_rows=m["count"],
        source_sha256=source.hexdigest(),
        recovered_sha256=recovered.hexdigest(),
        chain_verified=True,
        model_bytes=base.stat().st_size,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--iso", action="store_true", help="Use xorriso multisession instead of the packet model"
    )
    parser.add_argument("--n", type=int, default=50, help="Critical messages per checkpoint")
    args = parser.parse_args()
    if args.n < 1:
        parser.error("N must be positive")
    POLICY["critical_messages"] = args.n
    with TemporaryDirectory() as directory:
        result = simulate(Path(directory), "iso" if args.iso else "pkt")
        print(json.dumps(result, indent=2))
