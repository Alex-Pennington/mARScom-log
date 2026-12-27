"""Compare N values against the reference CD-R budget, including a year-end flush."""

import csv
import sys

from full_disc import DAY, POLICY, windows
import journal as j
import packet

YEAR = 365 * 86400
YEAR_ROWS = 365 * sum(hours * (messages + telemetry) for hours, messages, telemetry in DAY)


def project(n):
    j.require(type(n) is int and n > 0, "Expected positive integer N")
    policy = dict(POLICY, critical_messages=n)
    free = j.CAPACITY
    checkpoints = rows = 0
    annual_free = None
    for t, events in windows(DAY, policy):
        # At t == YEAR, year two has begun. Charge any still-pending year-one
        # records as a separate hypothetical flush, without changing the run.
        if t >= YEAR and annual_free is None:
            pending = sum(sec < YEAR for sec, _ in events)
            j.require(rows + pending == YEAR_ROWS, "Year boundary mismatch")
            annual_free = free - (packet.cost(pending, False) if pending else 0)
        cost = packet.cost(len(events), not checkpoints)
        if cost > free:
            return dict(
                n=n,
                rotation_seconds=t,
                days=round(t / 86400, 6),
                fits_year=annual_free is not None and annual_free >= 0,
                free_after_year_end_flush=annual_free,
                checkpoints=checkpoints,
                rows=rows,
                remaining=free,
            )
        checkpoints += 1
        rows += len(events)
        free -= cost


if __name__ == "__main__":
    for threshold in range(1, 51):
        result = project(threshold)
        if threshold == 1:
            writer = csv.DictWriter(sys.stdout, fieldnames=result.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(result)
        sys.stdout.flush()
