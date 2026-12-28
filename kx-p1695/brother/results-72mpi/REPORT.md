# Brother HL-L2480DW physical qualification at 72 modules per inch

**600 dpi met the minimum with parity. 300 dpi fell one symbol short.** Both resolutions recovered the exact 21,216-byte payload with page parity. Neither delivered a complete direct recovery. The only output files came from the parity-enabled passes. They matched each other byte for byte and independently matched this supplied SHA-256.

```text
25fa8b0d5d65f25abe84f6bf2d14f96aaae7a1f8541f91a32b7911e2984e59cc
```

## Comparison with the [36 MPI baseline](../results/REPORT.md)

| Measurement | 36 MPI / 300 dpi | 72 MPI / 300 dpi | 72 MPI / 600 dpi |
|---|---:|---:|---:|
| Expected symbols | 90 | 390 | 390 |
| Independently decoded | 90 | 386 | 387 |
| Independent recovery rate | 100% | 98.97% | 99.23% |
| Missing symbols | 0 | 4 | 3 |
| Page parity corrections | 0 | 4 | 3 |
| Direct complete pages | 3/3 | 0/3 | 1/3 |
| Direct recovery | PASS | FAIL | FAIL |
| Complete recovery with parity | PASS, 3/3 | PASS, 3/3 | PASS, 3/3 |
| SHA-256 verification | Both PASS | Parity PASS | Parity PASS |
| 99% independent minimum | PASS | FAIL | PASS |
| CUPS print time | 36 s | 38 s | Same sheets |
| Scan time | 19.004 s | 19.090 s | 49.199 s |
| Decode time, direct | 0.560 s | 1.662 s | 3.624 s |
| Decode time, parity | 0.664 s | 1.617 s | 3.541 s |

The minimum of 387 is rounded up from 99% of 390. The direct decoder requires every position, even if only a parity symbol is missing. It correctly exited 1 without publishing a payload at each resolution. The parity passes exited 0, including the deterministic filler check. No corruption was detected. The same three-day message stream is encoded at both densities. The additional positions at 72 MPI exercise filler, not a larger measured traffic sample.

## Sheet results

Both passes reported identical positions and detection methods. Times are seconds. Indices start at zero in row-major order. The last two positions (128 and 129) carry parity.

| Sheet | DPI | Independent | Rate | Missing | Method | Restored positions | Scan | Direct | Parity | With parity |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|---|
| [1](scans/300dpi/page-1.png) | 300 | 129/130 | 99.23% | 129 | grid+automatic | 1 | 6.381 | 0.514 | 0.504 | PASS |
| [2](scans/300dpi/page-2.png) | 300 | 128/130 | 98.46% | 119, 129 | grid+automatic | 2 | 6.374 | 0.488 | 0.504 | PASS |
| [3](scans/300dpi/page-3.png) | 300 | 129/130 | 99.23% | 129 | grid+automatic | 1 | 6.335 | 0.457 | 0.447 | PASS |
| [1](scans/600dpi/page-1.png) | 600 | 130/130 | 100% | None | grid | 0 | 16.386 | 0.550 | 0.530 | PASS |
| [2](scans/600dpi/page-2.png) | 600 | 129/130 | 99.23% | 129 | grid+automatic | 1 | 16.268 | 1.460 | 1.441 | PASS |
| [3](scans/600dpi/page-3.png) | 600 | 128/130 | 98.46% | 119, 129 | grid+automatic | 2 | 16.545 | 1.414 | 1.407 | PASS |

All four marks were located on every scan. The registered grid supplied every independently decoded position. Automatic detection ran on five scans per pass and added no positions. No scan relied on automatic detection alone. Each resolution lost one data position and the rest were parity positions. No page exceeded the two-erasure limit. Sheet 2 at 300 dpi and sheet 3 at 600 dpi used both available corrections.

## Spatial observations

Every miss was in the rightmost column of the 10 × 13 grid. Index 119 is row 12, column 10. Index 129 is the bottom-right corner. Sheet 3 stayed on the glass between passes and lost an additional symbol at 600 dpi. Higher resolution did not improve every sheet.

The [margin diagnostic](logs/scan/margins.txt) counts pixels darker than 128 outside the grid in narrow strips approximately 0.5–4 mm from its sides. On all six scans, dark pixels in the right strip were confined to the bottom two rows. They also occur on a fully decoded scan. The pattern is consistent with localized speckling. It cannot distinguish toner spread, marks on the glass or imaging artifacts. No gross clipping or mechanical feed fault was observed. Upper and lower registration spans ranged from 195.39 to 195.87 mm against a nominal 194.7 mm, about 0.35–0.60% longer. This includes both printer and scanner geometry.

## Hardware and procedure

Test performed on Munin, Ubuntu 24.04.5 LTS, using feature revision `1c88b02493127a051f77e17d3a8532a8df272f54`. The previous results and the kit were unchanged. The isolated Python 3.12.3 environment passed pip check and [all ten tests](logs/regression/tests.log) in 12.753 s. See [package versions](logs/regression/dependencies.txt) and [drivers](logs/regression/driver-versions.txt).

The [36 MPI replay](logs/regression/replay.log) recovered the original clipped page 1 with automatic detection alone (30/30, registration error). The grid decoded pages 2 and 3. With page parity disabled, all 21,216 bytes matched the archived payload using cmp. This replay was separate from the 72 MPI experiment.

**Printing.** Brother HL-L2480DW with driverless IPP Everywhere. The source was [mARScom-Brother-all.pdf](../mARScom-Brother-all.pdf). To enforce the three-sheet limit, pdfseparate and pdfunite selected only pages 7–9, without rasterizing. The extracted PDF was three 612 × 792 pt pages. Its text matched the source range with 72 modules/in and sheet labels 1–3. [Source and submitted hashes](logs/print/pdf-hashes.txt). No other pages or copies were submitted.

CUPS job `Brother_HL_L2480DW-7` completed three sheets and three impressions in 38 seconds from creation to completion. This measures the queue interval including processing. [Job attributes](logs/print/job-attributes.txt) confirm one copy, Letter, portrait, simplex, monochrome Gray, one page per sheet, no scaling or fit, High, 1200 dpi and toner saving requested off. The device advertises 300/600/1200 dpi and the driver exposes High. Physical raster resolution and firmware toner saving could not be independently measured. The operator confirmed all marks were visible with no obvious defects.

**Acquisition.** Same Brother flatbed via SANE airscan and eSCL. Available resolutions were 100, 200, 300 and 600 dpi. Used scanimage with Flatbed, Gray, origin 0,0, area 215.9 × 279.4 mm and PNG. No crop, sharpening or enhancements requested. Brightness and contrast neutral, gamma 1. Each original is an 8-bit grayscale PNG at 2550 × 3300 or 5100 × 6600. PNG is lossless for the pixels received. The device offers JPEG/PDF transport, so internal compression cannot be excluded. The three sheets were scanned in order 1, 2, 3 at 300 dpi and 3, 2, 1 at 600 dpi. Sheet 3 remained in place between resolutions.

**Decoding.** Only the physical scans for each resolution went into the unchanged scan.py at density 72. Each page carries 128 data and two parity positions in ten columns and thirteen rows. The direct pass requires all positions, including parity symbols, with native ECC200 correction active. The second pass permits two erasures per page. The decoder checks parity consistency, zlib, original length and digest, and all deterministic filler. Successful files were also checked with sha256sum against the independent digest. Internal ECC200 correction counts are unavailable. Scan times exclude handling. Decoder times include process startup. Per-page seconds come from the decoder.

## Engineering assessment and handoff

Use **600 dpi grayscale with page parity** as the minimum tested setting meeting both thresholds at 72 MPI. It reached the independent minimum exactly and took about 2.58 times as long to scan as 300 dpi. For a workflow requiring complete direct recovery, retain 36 MPI at 300 dpi. The 36 MPI comparison uses the published original decoder timings.

These three sheets do not establish long-term reliability or an upper density limit. A future test should separate print defects from scanner position effects by changing orientation on the same sheets and comparing failure coordinates. No additional print or scan is part of this run. Ownership returns to Cloud for independent review.

See [direct logs](logs/direct/), [parity logs](logs/parity/), [recovered traffic](recovered/), and [scan diagnostics](logs/scan/). Run `sha256sum -c SHA256SUMS` here to verify all evidence except the manifest itself.
