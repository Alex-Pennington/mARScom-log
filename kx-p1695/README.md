# Panasonic KX-P1695 print and scan kit

Use nine sheets of standard 9.5 × 11-inch tractor paper to compare **24, 36 and 72 modules per inch** for a general mARScom station. Start at 24, try 36 next and treat 72 as experimental. [Cloud results](CLOUD.md) cover generated images only. See the [capacity assessment](../KX-P1695-ECC200.md) for planning assumptions.

The tools generate files, read images and write recovered synthetic records. They have no printer or network transport, appliance access, production data input or service installation step.

## Generate the jobs

From this directory on Linux with Python 3.12, use a virtual environment. Choose new output paths. The commands below use the parent of the checkout.

```sh
python3 -m venv ../../kx-venv
. ../../kx-venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python generate.py ../../screen
python generate.py --full ../../month
```

Each destination contains a manifest with byte counts and SHA-256 digests and a directory for each density. Each directory contains one binary **job.prn** and one 300 dpi PNG per page. The PNGs come from replaying the binary stream. Use them to check layout and practice recovery. Printing a PNG through a page-layout application bypasses the mode under test.

| Job | General station content per density | Sheets at 24 / 36 / 72 modules per inch |
|---|---|---|
| screen | Same first 3 days, 21,216 bytes, with deterministic filler to exercise every symbol | 3 / 3 / 3 |
| month | Entire 30 days, 212,160 bytes, with only final-page padding | 18 / 7 / 2 in the tested build |

The nine-sheet screening job compares equal traffic on equal sheet counts. A dense sheet can contain mostly or entirely filler. The decoder verifies every filler byte. The separate month run measures packing efficiency and tests the complete workload. Each day has 50 fixed 80-byte message or acknowledgement records and 24 hourly 128-byte telemetry summaries, including LF. A seeded generator varies stations, message references, times and measurements. Synthetic repetition favors compression.

## Physical procedure for the operator

1. Record printer serial number, emulation, ribbon condition, paper, scanner and software versions. Start with all pins working. Use a fresh ribbon first. Reserve the printer for the test.
2. Select **Epson FX-1050** emulation, 8-bit data, automatic LF on CR **off**, no skip over perforation and a raw, binary-transparent connection. Align the left margin to the printable paper inside the tractor strips. Set top of form about 0.2 inch below the perforation. The raster occupies 8 × 10.56 inches including four black registration squares, title and SHA-256. The code grid is within 8 × 10 inches. Check clearances before printing.
3. When approved, send only the selected job.prn unchanged to the verified printer. For a known raw CUPS queue the command is `lp -d QUEUE_NAME -o raw ../../screen/24/job.prn`. Do not use a text filter or driver scaling. Some CUPS versions lack raw support. Stop if the first bands print as text, double-feed or clip. Record time from first motion through final form feed. Restore the normal printer settings afterwards.
4. Keep three consecutive sheets together per density. Check heading, page number, full footer, quiet zones, registration squares and drift across perforations. Each symbol has a zero-based index in its binary header, numbered left-to-right then top-to-bottom. The final two positions hold parity.
5. Scan all nine upright sheets at **600 dpi grayscale**, then **300 dpi grayscale** and **300 dpi monochrome**. Export one lossless PNG or single-frame TIFF per page. Keep all four marks. Disable auto-cropping and enhancements. Also photograph each sheet straight-on in even light and scan a photocopy. Keep each condition and density in a separate folder. Record scan time separately.
6. Repeat on copies with one, then two entire data symbols masked per sheet, leaving other quiet zones and corner marks intact. Three masks on a page should cause rejection. Do not damage hardware to simulate a failed pin.

## Recover on a separate computer

Copy the kit and dependencies to the reader. Provide only the scans of **one complete job at one density**. The reader needs no manifest, raw printer file, source traffic or network. Supply a fresh output name each time. Replace the example preview filenames with real scans for the physical trial.

```sh
python scan.py 36 raw-check.txt ../../screen/36/*.png --no-parity > direct.jsonl
python scan.py 36 recovered.txt ../../screen/36/*.png > corrected.jsonl
sha256sum recovered.txt
```

The first pass requires every symbol, including the two parity symbols, to decode independently. Native ECC200 correction is always active. The second allows two erased positions per sheet. The JSON lines record expected and decoded symbols, missing indices, errors and elapsed decode time. An unreadable page has zero usable symbols. Exit status zero means the reconstructed stream passed verification. Compare its digest with the printed value and the independently retained manifest. Record failures too. Output is opened exclusively only after verification. For multiple attempts use fresh filenames. Use upright portrait scans and preserve all four marks whenever possible.

### Automatic recovery when marks are clipped

The scanner tries the registered grid first. If registration fails or any tile is unreadable, it searches the whole scan for Data Matrix symbols, first with a white border in memory and then, if needed, without it. The input stays unchanged. It uses CRC-checked headers to place blocks by index. Mixed page identities, wrong densities and conflicting blocks fail recovery. If a registered grid still has gaps, adaptive sampling retries only the missing positions in the original pixels. It tests up to 48 offsets nearest first, spanning half a module in each direction. A retry must pass the symbol CRC and match the page identity, density and expected position. Without a usable registration transform only automatic detection is available. All paths use the same parity and stream integrity checks.

The JSON field `method` identifies the stages attempted in order, e.g. `grid+automatic+adaptive`. Each successful adaptive retry adds an entry to `adjustments` with its zero-based index and horizontal and vertical offsets (`dx`, `dy`) in sixths of a module, positive right and down. For fallback attempts, `grid_decoded` counts symbols read before automatic detection, and `registration_error` records a failed registration. The flag `--no-parity` still permits automatic detection and requires every symbol.

Replay Munin's first placement with the original physical scans from this directory:

```sh
d=brother/results/scans/300dpi
python scan.py 36 first-placement.txt --no-parity "$d/first-placement/page-1.png" "$d/page-2.png" "$d/page-3.png"
cmp first-placement.txt brother/results/recovered.txt
```

The initial 300 dpi scan of page 1 had clipped marks. On this fixture automatic detection recovered all 30 positions, including both parity symbols. Pages 2 and 3 used the regular grid. The original [Brother report](brother/results/REPORT.md) documents the earlier scanner version.

### Replay the Brother 72 modules/in trial

The [original report](brother/results-72mpi/REPORT.md) predates adaptive sampling. On those same three sheets, the updated reader decoded 390/390 symbols at both scan resolutions with page parity disabled. At 300 dpi adaptive sampling recovered four previously missed positions across the three sheets. At 600 dpi it recovered three. Each output matched the 21,216-byte reference. These scans informed the offset search, so validate on fresh sheets before drawing conclusions about reliability.

```sh
out=$(mktemp -d)
for dpi in 300dpi 600dpi; do
    base=brother/results-72mpi
    python scan.py 72 "$out/$dpi.txt" "$base/scans/$dpi"/page-*.png --no-parity &&
        cmp "$out/$dpi.txt" "$base/recovered/$dpi/parity.txt" || exit 1
done
```

### Acceptance criteria

For each density and normal scan mode require **at least 99% independent symbol recovery**, **100% complete jobs after parity** and **zero incorrect outputs**. Round the required direct count up (36/36, 90/90 and 387/390). Require full recovery with one and two deliberately lost symbols separately. Track rescans, seconds per sheet, original bytes per sheet and print/scan/decode times. Repeat a passing setting with worn ribbons and longer jobs before operational use.

## Wire format and printer references

- Compress the complete sample with zlib level 9. Prefix the compressed bytes with a four-byte big-endian original length and 32-byte original SHA-256. Append deterministic SHAKE-256 filler seeded by that digest. This adds 36 bytes per job before padding.
- Each sheet holds 12, 30 or 130 ECC200 symbols. Data blocks have 186 bytes. Two extra blocks are Reed-Solomon parity over each byte column using reedsolo's default GF(256) field. A missing sheet cannot be reconstructed.
- Each 202-byte Base 256 segment contains a 12-byte big-endian header (`K1`, one-byte density and index, first four digest bytes, two-byte page and total), CRC32 of header plus block, then the block. CRC failures become erasures. Neither CRC nor SHA provides authentication. Each 52 × 52 symbol includes two interleaved ECC200 blocks with 102 data and 42 check codewords each. Add one white module on every edge.
- The 9-pin printer uses its upper eight pins with ESC * mode 7. Each band has 1,152 columns, MSB at the top, and feeds 8/72 inch between bands. The job sets 11-inch forms and unidirectional mode. Every sheet ends with CR and FF. See Panasonic's [graphics commands](https://www.manua.ls/panasonic/kx-p1695/manual?p=109), [line spacing](https://www.manua.ls/panasonic/kx-p1695/manual?p=111), [form length](https://www.manua.ls/panasonic/kx-p1695/manual?p=115) and [direction and carriage return](https://www.manua.ls/panasonic/kx-p1695/manual?p=124).

### Panasonic 24 MPI replay

After grid, automatic and adaptive sampling, the 24 MPI reader retries
unread cells with [impact.py](impact.py). If registration failed, it can
estimate the centers of partially clipped bottom squares from their width
and visible top edge. The JSON report records this as
`estimated_bottom_marks` and lists the recovered positions in `impact_indices`.

The sampler averages pin streaks and tracks vertical drift separately for
each symbol. It selects an ordered path through the module rows using
contrast, agreement with the ECC200 borders and a penalty for feed jumps.
It redraws only the fixed edges of the four regions. All 2,304 interior
bits come from scan measurements. ZXing and the existing CRC, header,
position, page parity and stream checks still apply. No reference data
enters the decoder.

From this directory, verify Thirdi's original files and run the regression:

```sh
(cd panasonic/results-24mpi && sha256sum --quiet -c SHA256SUMS)
python -m unittest -v test_impact
```

All three [600 dpi attempts](panasonic/results-24mpi/REPORT.md) improved
from 0/12 to **12/12 without page parity**. The test compares each decoded
block with the generated reference after reading the physical scan.
These are three copies of page 1 used during development. Supplying them
together to scan.py correctly fails as duplicate pages. A fresh three-page
physical trial at 24 MPI is still required.

Additional cloud checks on those scans:

- Pairing each physical first page separately with generated previews of
  pages 2 and 3 recovered the expected 21,216 bytes and SHA-256 without
  page parity. This checks integration only.
- Masking positions 0, then 0–1, then 0–2 on copies of attempt 3 recovered
  the exact page with one or two erasures and rejected three.
