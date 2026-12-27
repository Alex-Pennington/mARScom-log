# KX-P1695 cloud test results

**Start physical trials at 24 modules/in, then evaluate 36.** The 36 setting held 5,208 bytes per sheet before stream overhead and survived the simulated skipped pin. At 72, every symbol failed that condition. Real print quality, feed drift, printer speed, scanner performance and ribbon life remain unmeasured.

## Reproduction

Linux, Python 3.12.14, NumPy 2.5.5, Pillow 13.0.0, opencv-python-headless 5.1.0.95, reedsolo 1.7.0 and zxing-cpp 2.3.0. Follow [the kit instructions](README.md) to generate both jobs, then run from the kit directory with a new CSV path.

```sh
python -m unittest -v
python simulate.py ../../screen ../../trial.csv
```

Six unittest methods passed. Checks include the deterministic workload, all 66 pairs of erased positions on a 12-symbol sheet, 15 selected pairs each at 30 and 130 positions, three erasures, CRC, parity, SHA and padding corruption, incomplete or duplicate sets, wrong density, truncated jobs and image round trips. Separate CLI runs recovered all six jobs from PNG previews without page parity and refused to overwrite existing files.

## General station data

| Sample | Original bytes | zlib bytes | 24 modules/in | 36 modules/in | 72 modules/in |
|---|---:|---:|---:|---:|---:|
| First 3 days with screening padding | 21,216 | 3,682 | 3 sheets | 3 sheets | 3 sheets |
| Complete 30 days | 212,160 | 33,413 | 18 sheets | 7 sheets | 2 sheets |

All recovered bytes matched the input at every density. The measured 6.35:1 monthly compression reflects repeated synthetic templates. Keep the separate 3:1 planning assumption until actual traffic is measured.

- Three-day SHA-256: `25fa8b0d5d65f25abe84f6bf2d14f96aaae7a1f8541f91a32b7911e2984e59cc`
- Thirty-day SHA-256: `8fe7eb4dd56d474afcb533ed20c84455eba5bb1d5b1b84894bfd1939c83fd864`

## Simulated scans

[Per-page CSV](cloud.csv) contains 81 observations, nine sheets under nine conditions. Each cell below counts independently decoded symbols across three sheets before page parity. A recovered job must pass parity checks, zlib decoding, length, SHA-256, deterministic filler and byte-for-byte comparison.

| Condition | 24 modules/in | 36 modules/in | 72 modules/in | Verified three-page jobs |
|---|---:|---:|---:|---|
| 600 dpi grayscale | 36/36 | 90/90 | 390/390 | All |
| 300 dpi grayscale | 36/36 | 90/90 | 390/390 | All |
| 300 dpi monochrome | 36/36 | 90/90 | 390/390 | All |
| Blur and threshold | 36/36 | 90/90 | 390/390 | All |
| Perspective and JPEG | 36/36 | 90/90 | 390/390 | All |
| One data symbol covered per page | 33/36 | 87/90 | 387/390 | All with parity |
| Two data symbols covered per page | 30/36 | 84/90 | 384/390 | All with parity |
| Three data symbols covered per page | 27/36 | 81/90 | 381/390 | All rejected as expected |
| Fifth pin skipped every band | 36/36 | 90/90 | 0/390 | 24 and 36 only |

The simulation reads each binary printer job and renders circular strikes of nominal 0.30 mm diameter on a 720 dpi grid. It downsamples with area averaging and applies Gaussian blur. Copy and camera scenarios use additional blur with thresholding or a fixed perspective transform with JPEG quality 75. Erasure cases mask the first one, two or three data positions on each page. The pin case removes row five of each eight-row band before rendering. The decoder uses square marks, perspective correction and ZXing with center-sampling retries. Its retries were tuned on these screening cases. These deterministic trials are reproducibility checks, not independent measurements of field reliability.

The printer stream parser checks command framing and raster agreement. Only hardware can verify ESC/P compatibility, actual top of form, dot overlap, streaks, ribbon variation, paper motion and recovery from real scans. No print jobs were sent.
