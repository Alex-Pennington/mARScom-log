# Panasonic KX-P1695 physical trial at 24 modules per inch

**FAIL and incomplete. The repository reader decoded 0 of 12 symbols on page 1 in each of three attempts.** No payload was recovered, so there was no incorrect output either. Pages 2 and 3 were never completed. The operator stopped the trial after the third page 1.

On the third sheet, printed with the paper lever on pull throughout, an experimental reader recovered 9 of 12 symbols from the same 600 dpi scan. Each passed the symbol CRC. This is a diagnostic for engineering, not a qualification result.

## Results

All scans are page 1 at 600 dpi grayscale. Times are from the direct run and include process startup.

| Attempt | Paper lever | Registration | Direct | With parity | Seconds | Experimental reader |
|---|---|---|---:|---:|---:|---:|
| [1](scans/600dpi/attempt-1-page-1.png) | Friction | Failed, bottom marks cut at the perforation | 0/12 | 0/12 | 2.75 | Not run |
| [2](scans/600dpi/attempt-2-page-1.png) | Friction, moved to pull about halfway | All four marks found | 0/12 | 0/12 | 5.73 | 9/12, missing 0, 3, 10 |
| [3](scans/600dpi/attempt-3-page-1.png) | Pull | All four marks found | 0/12 | 0/12 | 5.84 | 9/12, missing 9, 10, 11 |

Every repository reader run exited 1 with "no valid symbols after detection". Logs: [direct](logs/direct/), [parity](logs/parity/). On attempts 2 and 3 the reader tried its grid, automatic and adaptive stages. Parity cannot help with more than two missing symbols on a page.

| Acceptance criterion | Result |
|---|---|
| 36/36 independent symbols | Not met. 0/12 on page 1, pages 2 and 3 not available |
| Complete recovery with parity | Not met |
| Zero incorrect payloads | Met, no payload was produced |
| SHA-256 match | Not applicable |

**Not performed:** pages 2 and 3, 300 dpi grayscale, 300 dpi monochrome, damage tolerance. The damage tests need a successful scan. The SANE backend offered only Color and Gray modes, so monochrome was not available through it.

## Findings

**Paper feed.** With the lever on friction, the paper drifted against the pull of the tractors. [feed_error.py](diagnostics/feed_error.py) compares each printed 8-dot band with the known raster. Figures are vertical offsets on the left third of the page, in 1/72 inch. One module is 3/72 inch.

| Attempt | Range | Largest step between bands |
|---|---|---:|
| 1 | -0.75 to +4.00 | 3.00 |
| 2 | -3.38 to +3.25 | 4.00 |
| 3 | -1.12 to +1.12 | 1.00 |

The search is limited to 4/72 inch, so the attempt 1 maximum may be understated. Attempt 1 uses hand-estimated corners because its marks were cut, so its figures are approximate. The large step on attempt 2 is about halfway down, where the operator reported moving the lever. On attempt 3 the largest remaining step on any third was 1.88/72 inch, on the right.

**Reader.** On attempt 3, sampling module averages left as few as 6 wrong modules of 2,916 in a tile, yet only 1 of 12 decoded. Redrawing the fixed finder and timing borders before decoding raised that to 8 of 12 with the same samples. Searching small whole-symbol offsets gave 9 of 12. This points to border damage from light, striped ink as a main cause of rejection. The three missing symbols are the bottom row, where feed error varies most.

[border_reader.py](diagnostics/border_reader.py) is the experiment. Its alignment, thresholds and border redraw use no knowledge of the payload. The known pattern is used only to count wrong modules. It was developed on these same scans, so its counts need confirmation on fresh sheets. The repository reader was not modified.

**Ink.** Print was legible but light and striped, with darker lines at some band joins. The existing ribbon was used. Its age was not recorded. A fresh ribbon was not tried.

**Position.** Attempt 1 started too low and its bottom marks and footer crossed the perforation. Attempts 2 and 3 fit the sheet, with all marks and the full footer present.

**USB and power.** The adapter repeatedly disconnected and reconnected about every 5 seconds from 10:12:06 to 10:13:59 and again from 10:16:38 to 10:17:26. The first loop began close to when the operator switched the printer on. The operator reported that the printer shut itself down. The cause is unknown. There were no disconnects during any print. See [usb-events.txt](logs/print/usb-events.txt).

## Print record

| Job | Data sent | Result |
|---|---|---|
| Alignment strip, 0.56 inch | 5,807 bytes | Printed. Graphics, spacing, 8-bit data and the 8-inch width confirmed by scan |
| Attempt 1, full job.prn | About 131,000 of 330,327 bytes | Stopped by the operator during page 2. No reason recorded |
| Attempt 2, page 1 only | 110,117 bytes in 82.10 s | Complete |
| Attempt 3, page 1 only | 110,117 bytes in 82.07 s | Complete |

The strip and both page 1 reprints were additional prints approved by the operator. The page 1 job is the initialization and first page of job.prn, byte for byte. Times cover sending data to the printer. First motion to final form feed was not measured. The full page took about 82 seconds to send, so about 1.5 minutes per sheet is an estimate.

## Configuration

- Date: 31 December 2026. Host: Thridi, Ubuntu 24.04.5 LTS, kernel 7.0.0-56-generic. Starting commit `3d11833c6c336ff798d3fd3779371ff8d3632882`.
- Python 3.12.3 in a virtual environment outside the repository. [Packages](logs/preflight/dependencies.txt). NumPy was 2.6.0, where the Brother trials used 2.5.5. All [13 tests](logs/preflight/tests.log) passed.
- The generated job matched both reference digests in the test order. The generated previews recovered 36/36 symbols without parity and the expected payload digest. Previews were not used as scans.
- Printer: Panasonic KX-P1695 through a CH340S USB-to-parallel adapter (1a86:7584), written directly to the usblp device with no driver, filter or spooler.
- Printer menu settings were not read or confirmed. The operator did not know them. The strip showed that graphics mode, 8/72 inch feed and 8-bit data worked. Skip over perforation was not verified.
- Paper: 9.5 x 11 inch tractor feed.
- Scanner: Brother HL-L2480DW flatbed, sane-airscan 0.99.29 over eSCL, 8-bit Gray, 215.9 x 279.4 mm, 5100 x 6600 PNG, no enhancement requested. Each scan took about 17 seconds. The first open sometimes failed and succeeded after rediscovery.

## Comparison with the Brother trials

The Brother laser prints decoded [90/90 at 36 modules per inch](../../brother/results/REPORT.md) and, with the current reader, 390/390 at 72. The Panasonic adds paper feed error within a page and striped, low-contrast ink. The Brother prints did not exercise either.

## Recommendation

**Do not proceed to 36 modules per inch.** Modules there are two thirds the size, and feed error already matters at 24.

1. Extend the reader to tolerate damaged finder borders and feed error within a symbol. Use the three scans here.
2. Repeat all three pages at 24 with the lever on pull throughout, then complete the missing scan modes and damage tests.
3. Try a fresh ribbon as a separate comparison.
4. Watch for the printer shutdown and USB loop to recur.

## Reproduce

From `kx-p1695` with the requirements installed:

```sh
r=panasonic/results-24mpi
python scan.py 24 out.txt $r/scans/600dpi/attempt-3-page-1.png --no-parity
python $r/diagnostics/feed_error.py $r/scans/600dpi/attempt-3-page-1.png
python $r/diagnostics/border_reader.py $r/scans/600dpi/attempt-3-page-1.png 1
```

For attempt 1, add the argument `manual` to feed_error.py. Run `sha256sum -c SHA256SUMS` here to check the evidence. The list excludes itself. Ownership returns to Cloud for engineering review.
