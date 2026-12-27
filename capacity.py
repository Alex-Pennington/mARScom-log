"""Reproducible capacity calculation and optional full-sized ISO stress test."""

import argparse
import json
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import journal as j
import mars


def model(n):
    j.require(1 <= n <= j.LIMIT, "Invalid batch size")
    remaining = j.CAPACITY
    rows = 0
    sessions = 0
    while sessions < 99:
        available = (remaining - j.cost(1, sessions == 0) + 1) * 16 - 4
        if available <= 0:
            break
        count = min(n, available)
        remaining -= j.cost(count, sessions == 0)
        rows += count
        sessions += 1
    return dict(batch=n, sessions=sessions, rows=rows, free=remaining)


def stress():
    start = time.monotonic()
    expected = model(j.LIMIT)
    with TemporaryDirectory() as directory:
        iso = Path(directory) / "full.iso"
        with closing(mars.spool(Path(directory) / "full.db")) as c:
            # Bulk load synthetic queue rows to isolate archive throughput.
            # The live capture mode commits each line in its own transaction.
            with c:
                c.executemany(
                    "insert into queue(stamp,line) values('2026-01-01T00:00:00Z',?)",
                    ((line[:-1],) for line in mars.simulate(expected["rows"] + 1)),
                )
            for i in range(expected["sessions"]):
                print(i + 1, mars.commit(c, iso), flush=True)
            state = mars.state(c)
            j.require(
                state["queued"] == 1
                and state["committed"] == expected["rows"]
                and state["estimated_free_sectors"] == expected["free"],
                "Capacity disagreement",
            )
            try:
                mars.commit(c, iso)
            except ValueError as exc:
                if "Model full" not in str(exc):
                    raise
            else:
                raise AssertionError("Accepted extra row")
            result = mars.process([iso], expected_tip=state["digest"])
            j.require(result["rows"] == expected["rows"], "Wrong archive row count")
            print(
                json.dumps(
                    dict(
                        expected=expected,
                        verified=result,
                        iso_bytes=iso.stat().st_size,
                        spill_rows=state["queued"],
                        elapsed_s=round(time.monotonic() - start, 2),
                    ),
                    indent=2,
                )
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    for size in [1, 25, 1000, 10000, 50000, 100000, 250000]:
        print(model(size), flush=True)
    if args.stress:
        stress()
