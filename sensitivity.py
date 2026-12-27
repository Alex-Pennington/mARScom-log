"""Sector-only projections. Compare the baseline with full_disc.py's readback run."""

import json
from collections import Counter
from full_disc import DAY, POLICY, windows
import packet
import journal as j


def estimate(profile):
    free = j.CAPACITY
    reasons = Counter()
    rows = 0
    for time, events in windows(profile):
        cost = packet.cost(len(events), not rows)
        if cost > free:
            return dict(
                profile=profile,
                days=time / 86400,
                rotation_seconds=time,
                rows=rows,
                checkpoints=sum(reasons.values()),
                remaining=free,
                triggers=dict(reasons),
            )
        rows += len(events)
        reasons[
            "critical"
            if sum(k == 0 for _, k in events) == POLICY["critical_messages"]
            else "bytes"
            if len(events) * j.WIDTH == POLICY["max_payload_bytes"]
            else "age"
        ] += 1
        free -= cost


if __name__ == "__main__":
    for name, profile in [
        ("mixed day", DAY),
        ("quiet", [(24, 12, 60)]),
        ("routine", [(24, 120, 120)]),
        ("busy", [(24, 600, 360)]),
        ("heavy telemetry", [(24, 120, 3600)]),
        ("one message per second", [(24, 3600, 120)]),
    ]:
        print(json.dumps(dict(name=name, **estimate(profile))), flush=True)
