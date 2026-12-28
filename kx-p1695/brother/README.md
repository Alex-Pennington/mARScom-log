# Munin · Brother physical print and scan baseline

Use the Brother multifunction printer and scanner only. Start with one copy of **mARScom-Brother-36.pdf** (three US Letter sheets, 36 modules/in). The nine-page PDF is for an extended trial. Do not send Panasonic raw .prn files to the Brother.

## Prepare on Munin

From the feature branch checkout root, run these commands in Bash. Keep the same shell open. The temporary work area is a new private directory under the home directory. Leave all evidence there.

```bash
cd kx-p1695
run=$(mktemp -d "$HOME/marscom-brother.XXXXXXXX")
echo "$run"
mkdir "$run/scans"
python3 -m venv "$run/venv"
source "$run/venv/bin/activate"
python -m pip install -r requirements.txt
python -m unittest -v
lpstat -p -d
scanimage -L
```

Use Python 3.12 if available. Stop before printing if any regression test fails. Identify the actual Brother queue and scanner. Inspect supported options with `lpoptions -p "$queue" -l` and `scanimage -d "$device" --help` after setting the two variables. If ambiguous, ask the operator which device to use.

## Print and scan

1. Print the three-page PDF once via the normal PDF driver. Select US Letter, portrait, 100% actual size, simplex, monochrome, highest quality and toner or ink saving off. Disable fit, shrink, crop and borderless enlargement. For queues supporting the IPP options, use the following example after confirming the settings. Use the driver dialog if needed.

   ```bash
   lp -d "$queue" -n 1 -o media=Letter -o sides=one-sided -o print-scaling=none \
      -o print-color-mode=monochrome -o print-quality=5 brother/mARScom-Brother-36.pdf
   ```

2. Check all four black squares, the page number and the SHA-256 footer on every sheet. The horizontal distance between square centers should be 7.67 inches (194.7 mm). Record printer model, job ID, settings and elapsed time. If clipped or scaled, stop and report before reprinting.
3. Ask the operator to place each printed sheet upright on the flatbed. Scan full Letter at 300 dpi grayscale without cropping, automatic exposure adjustments, sharpening or compression losses. Save one PNG per sheet in the scans directory. For SANE devices supporting these options, set n to 1, 2 or 3 and run once for each sheet after placement.

   ```bash
   scanimage -d "$device" --mode Gray --resolution 300 -x 215.9 -y 279.4 \
      --format=png > "$run/scans/page-$n.png"
   ```

4. Retain originals. If any symbols fail, rescan the same sheets at 600 dpi grayscale into a new directory and keep results separate. Never use PDF renders or generated previews as physical scans.

## Recover and report

Run both passes independently, even if the first fails. The first pass requires all 90 symbols without page parity. ECC200 correction remains active. The second pass permits two missing symbols per sheet. For any repeat use new output paths.

```bash
python scan.py 36 "$run/direct.txt" "$run"/scans/page-{1,2,3}.png --no-parity > "$run/direct.jsonl" 2> "$run/direct.err"
echo "Direct exit $?"
python scan.py 36 "$run/recovered.txt" "$run"/scans/page-{1,2,3}.png > "$run/recovery.jsonl" 2> "$run/recovery.err"
echo "Recovery exit $?"
cat "$run"/*.jsonl "$run"/*.err
wc -c "$run/recovered.txt"
echo "25fa8b0d5d65f25abe84f6bf2d14f96aaae7a1f8541f91a32b7911e2984e59cc  $run/recovered.txt" | sha256sum -c -
```

Expect 21,216 recovered bytes. Report direct counts out of 30 per sheet, missing indices, recovery status, digest comparison, elapsed times and evidence directory. A successful recovery with missing symbols still falls short of the 90/90 direct target. Never count a digest mismatch as success. Leave the repository unchanged. No commits, pushes or additional print jobs.

## Extended trial

If requested separately, the all-density PDF contains 24 modules/in on pages 1–3, 36 on pages 4–6 and 72 on pages 7–9. Pages 4–6 duplicate the initial trial. Keep each three-sheet set separate and use the corresponding density argument in both commands. The same digest applies to all three sets. Expect 36, 90 and 390 independent symbols respectively. Brother results do not qualify the KX-P1695 hardware.
