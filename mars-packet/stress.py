"""Fill the modeled CD-R. Every simulated packet uses fsync and readback."""

from pathlib import Path
import tempfile
import time
import hashlib
import packets as p
import journal as j


class Comparison:
    def __init__(self):
        self.h = hashlib.sha256()

    def write(self, v):
        self.h.update(v)


def run(rows):
    n = p.capacity(1)
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as d, (Path(d) / "model.pkt").open("x+b", buffering=0) as f:
        model = p.Model(f.fileno(), 1)
        expected = Comparison()

        def source():
            for i in range(n * rows):
                row = f"{i + 1:012d} RX SLOT {i // rows + 1}".encode().ljust(80)
                expected.write(row + b"\n")
                yield "2026-01-01T00:00:00Z", row

        last = p.record(model, p.groups(source(), rows), 1)
        try:
            p.send(model, [(j.utc(), b"overflow")], last["stream"], last, 1)
        except ValueError as exc:
            if "Insufficient writable" not in str(exc):
                raise
        else:
            raise AssertionError("Budget overrun")
        recovered = Comparison()
        final = p.inspect_model(model, recovered, last["digest"])
        j.require(expected.h.digest() == recovered.h.digest(), "Different reconstructed rows")
        print(
            dict(
                width=1,
                rows_per_packet=rows,
                readback=p.summary(final),
                overflow="refused",
                model_size=f.seek(0, 2),
                elapsed_s=round(time.monotonic() - start, 2),
                output_matches=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    run(1)
    run(12)
