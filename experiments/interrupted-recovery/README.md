# Interrupted weekly backups on Munin

Read the [report](REPORT.md) and [original plan](../../INTERRUPTED-RECOVERY.md). The [general](general.json) and [aggregate](aggregate.json) evidence files collect the original manifests, per-case results, corruption offsets and writer traces keyed by relative filename. The [second run](reproduction.json) holds results and the last lines of each trace from a separate container, including the [follow-up controls](REPORT.md#follow-up-controls), with its [test output](reproduction-tests.txt). In each trace the final total counts accepted image bytes. The report's review-file paths refer to the complete local archive on Munin. This review branch excludes databases, disk images, binaries and production scripts.

## Reproducing the file-only experiment

Use an isolated, disposable Linux x86-64 worktree on scratch storage. Reconstruct and test the four phases following [the handoff](../../MUNIN-RECONSTRUCTION.md). Verify the script hashes against the report. Copy this directory's lab folder directly under that worktree root. Start with no previous profile directories. Use the versions listed in the report and a trusted local SQLite CLI at lab/usr/bin/sqlite3. The sandbox launcher requires local sudo access to Bubblewrap. Inspect it before use. It drops privileges for restore and exposes only one image and one case workspace alongside runtime tools.

Run from the worktree root with Python assertions enabled. Do not install the tracing shim on the system PATH. The trial harness selects it only during the controlled image backup. The observer terminates its own child writer.

```bash
set -eu
export TMPDIR="$PWD/lab/tmp" PATH="$PWD/lab/usr/bin:$PATH"
mkdir -p "$TMPDIR" lab/trace
gcc -Wall -O2 lab/observer.c -o lab/trace/xorriso
for p in general aggregate; do
  python3 lab/build.py "$p"
  python3 lab/trial.py "$p" clean
  id=$(awk '/^Recorded and verified/{print $4}' "lab/$p/clean/writer.log")
  test -n "$id"
  xorriso -no_rc -indev "stdio:$PWD/lab/$p/clean/case.iso" \
    -find "/mARScom/$id" -type f -exec report_lba -- -end \
    >"lab/$p/clean/extents" 2>&1
  tail -6 "lab/$p/clean/trace"
done
```

Before continuing confirm that each clean trace ends with an fsync, two 32 KiB header writes at offsets 0 and 32768, and a final fsync. The thresholds and report assume this layout. Inspect the pilot listings for historical selection. Use only the case names below.

```bash
set -eu
for p in general aggregate; do
  for c in 10 50 90 meta; do python3 lab/trial.py "$p" "$c"; done
  python3 lab/recover.py "$p"
  for c in payload header1 header2; do
    if [ "$p" = general ] && [ "$c" = header1 ]; then continue; fi
    python3 lab/trial.py "$p" "$c"
    python3 lab/header.py "$p" "$c"
  done
  python3 lab/descriptor.py "$p"
done
python3 lab/check_extent.py
```

The original session IDs and hashes are run-specific. Review the JSON, logs and syscall boundaries before drawing conclusions. The archived report generator and narrative describe the original run and assume its results. Refresh the narrative, tool versions and comparison audit for any new run. File-backed behavior cannot establish physical media durability.
