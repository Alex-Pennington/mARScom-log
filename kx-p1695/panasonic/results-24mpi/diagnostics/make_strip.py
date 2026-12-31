"""Five-band (0.56 in) mode 7 test strip. Writes a file only, never opens the printer."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from printer import INIT, BAND, WIDTH, preview
out = Path(sys.argv[1]); H = 40
d = np.zeros((H, WIDTH), np.uint8)
# Edge squares at the same columns as the job's registration marks, 12/72 in square.
for x in (6, 558): d[4:16, 2*x:2*x+24] = 1
# Vertical bars across all bands: gaps reveal extra line feeds or a lost top pin (7-bit data).
for x in (100, 288, 476): d[:, 2*x:2*x+16] = 1
# All 256 byte values, two columns each: shows control bytes pass as graphics.
v = np.repeat(np.arange(256, dtype=np.uint8), 2)
d[16:24, 230:230+512] = np.unpackbits(v[None, :], axis=0)
# 24 modules/in checkerboard, 12 x 5 modules of 3 x 3 units.
cb = (np.indices((5, 12)).sum(0) % 2).astype(np.uint8).repeat(3, 0).repeat(6, 1)
d[24:39, 800:800+72] = cb
job = bytearray(INIT)
for y in range(0, H, 8):
    job += BAND + np.packbits(d[y:y+8], axis=0).tobytes() + b"\r\n"
out.with_suffix(".prn").write_bytes(job)
full = np.zeros((760, WIDTH), np.uint8); full[:H] = d
preview(full, 300).crop((0, 0, 2400, 200)).save(out.with_suffix(".png"))
# Independent parse back
o = len(INIT); bands = []
while o < len(job):
    assert job[o:o+5] == BAND; bands.append(np.unpackbits(np.frombuffer(job, np.uint8, WIDTH, o+5)[None], axis=0))
    assert job[o+5+WIDTH:o+7+WIDTH] == b"\r\n"; o += 7+WIDTH
assert np.array_equal(np.vstack(bands), d); print(len(job), "bytes,", len(bands), "bands, height", H/72, "in, no form feed")
