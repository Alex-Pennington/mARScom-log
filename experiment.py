"""Compare CD-R simulations using identical numbered critical input."""

import json
import tempfile
from contextlib import closing
from pathlib import Path

import checkpoint
import mars


def run(folder, suffix, count):
    base = folder / ("station." + suffix)
    policy = checkpoint.load(Path(__file__).with_name("policy.json"))
    events = []
    with closing(mars.spool(folder / (suffix + ".db"))) as db:
        rows = [f"{i:012} RX TEST".encode().ljust(80) + b"\n" for i in range(1, count + 1)]
        list(mars.enqueue(db, rows))
        checkpoint.drain(db, base, policy, emit=events.append)
        volumes = list(dict.fromkeys(Path(r["path"]) for r in events))
        with tempfile.TemporaryFile() as f:
            result = mars.process(volumes, output=f, expected_tip=events[-1]["digest"])
            f.seek(0)
            if f.read() != b"".join(rows):
                raise ValueError("Recovery mismatch")
        return dict(
            model=suffix,
            threshold=policy["critical_messages"],
            verified_rows=result["rows"],
            checkpoints=len(events),
            volumes=len(volumes),
            charged_sectors=db.execute("select sum(sectors) from ledger").fetchone()[0],
            remaining_queue=mars.state(db)["queued"],
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        for kind in ("pkt", "iso"):
            print(json.dumps(run(Path(root), kind, 2500)), flush=True)
