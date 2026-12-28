# Brother HL-L2480DW physical recovery at 36 modules per inch

**PASS after centering page 1.** All 90 ECC200 symbols decoded independently from three physical 300 dpi scans. Both passes recovered 21,216 bytes. Each matched the independent SHA-256 below and the two outputs matched byte for byte. No corruption was detected. One preliminary scan failed registration and is included in the evidence.

```text
25fa8b0d5d65f25abe84f6bf2d14f96aaae7a1f8541f91a32b7911e2984e59cc
```

| Page | Scan DPI | Expected | Decoded | Missing | Parity recovered | Result |
|---|---:|---:|---:|---|---:|---|
| 1 | 300 | 30 | 30 | None | 0 | Pass |
| 2 | 300 | 30 | 30 | None | 0 | Pass |
| 3 | 300 | 30 | 30 | None | 0 | Pass |
| Total | 300 | 90 | 90 | None | 0 | 3/3 |

| Page | Scan seconds | Direct decode seconds | Parity-enabled decode seconds | Upper / lower mark spacing (mm) |
|---|---:|---:|---:|---|
| [1](scans/300dpi/page-1.png) | 6.340 | 0.131 | 0.171 | 195.44 / 195.36 |
| [2](scans/300dpi/page-2.png) | 6.335 | 0.108 | 0.138 | 195.75 / 195.75 |
| [3](scans/300dpi/page-3.png) | 6.329 | 0.113 | 0.130 | 195.78 / 195.82 |

Successful scans took 19.004 s combined, excluding handling. Each PNG is 2550 × 3300 pixels. All 12 registration marks were located on these scans. The nominal 194.7 mm horizontal spacing measured about 0.3–0.6% larger using nominal scanner resolution. This measurement includes printer and scanner geometry. No jam or feed failure was reported. The initial page 1 scan shows dark flecks near the lower right. Their origin is uncertain.

## Recovery

The unchanged scan.py processed only the three centered physical PNGs, with density 36 and fresh output paths. The [direct pass](logs/direct/300dpi/pages.jsonl) used --no-parity. The [second pass](logs/parity/300dpi/pages.jsonl) allowed two erased symbols per page. Both included native ECC200 correction and both returned status 0. End-to-end command times were 0.560 s direct and 0.664 s with parity enabled. No positions were missing, including parity positions 28 and 29. The kit does not report internal ECC200 codeword corrections. The [recovered text](recovered.txt) is the parity-enabled output.

Neither pass needed a 600 dpi rescan. The registration failure occurred before the first complete three-page scan set. No individual symbols failed on the registered pages.

## Method and equipment

On 27 December 2026 local time, Munin ran the unmodified kit at `a220cda9a42ab39af8d364fe0b5c800ec062900e` on Ubuntu 24.04.5 LTS with Python 3.12.3 in a private virtual environment. All six regressions passed in 9.947 s. Dependencies were NumPy 2.5.5, OpenCV headless 5.1.0.95, Pillow 13.0.0, reedsolo 1.7.0 and zxing-cpp 2.3.0. Regression images were excluded from physical recovery.

**Printer.** Brother HL-L2480DW, driverless IPP Everywhere, cups-daemon 2.4.7-1.2ubuntu7.17, cups-filters 2.0.0-0ubuntu4.1. The installed brlaser 6-3build2 driver was unused. Advertised printer resolutions were 300, 600 and 1200 dpi. The queue mapped High to 1200 × 1200 dpi. The printer advertised those resolutions for URF and only 600 dpi for PWG raster. The effective hardware raster was not independently measured.

CUPS job `Brother_HL_L2480DW-6` printed one copy of [mARScom-Brother-36.pdf](../mARScom-Brother-36.pdf), source SHA-256 `057ad241877e476c1ec626ccbf9ed4a6d3d364970a4ca89f848b086be0e7340a`. CUPS reported three impressions and three sheets completed in 36 s from job creation to completion. Mechanical timing was not independently observed. Recorded job options were Letter, portrait, simplex, one page per sheet, monochrome Gray, High, 1200 dpi, scaling none, fit-to-page false and toner saving off. The queue did not expose a dedicated toner-save control, so firmware application of that request is unverified. The operator reported all three pages looked complete. No reprints.

**Scanner.** Same Brother flatbed, SANE libsane1 and sane-utils 1.2.1-7build4 with sane-airscan 0.99.29-0ubuntu4 via eSCL. Available resolutions were 100, 200, 300 and 600 dpi. Full Letter from origin 0,0 at 215.9 × 279.4 mm, 8-bit Gray, no software cropping, sharpening or enhancement. SANE PNGs are preserved byte for byte. The scanner offered JPEG and PDF transport. PNG preserves the received pixels but does not establish lossless acquisition inside the scanner.

**Handling and diagnostics.** The device initially advertised a link-local address. A temporary host route for the Brother was removed once its regular address became available. The first page 1 scan (7.304 s) showed clipped right-hand squares and failed registration before individual symbol decoding. Its [original PNG](scans/300dpi/first-placement/page-1.png) and diagnostics are retained separately. A discovery failure on the next open (1.636 s) produced no image. The same scanner was pinned in a private SANE configuration. Repositioning the same print centered across the glass allowed all four marks to be located. This was a placement failure, not evidence of individual ECC200 symbol damage.

## Engineering assessment and handoff

This run establishes a physical baseline for these three synthetic pages on this Brother at 36 modules per inch. The decoder depends on intact corner marks. Check them immediately after acquisition and center the sheet before increasing resolution. One run cannot establish long-term reliability, physical erasure tolerance or Panasonic performance. The nine-page test was not run. Ownership returns to Cloud for engineering review.

Run `sha256sum -c SHA256SUMS` from this directory to check the evidence. The checksum list excludes itself.
