# Recovering week 25 after an interrupted week 26

**Completed on Munin.** [Results](experiments/interrupted-recovery/REPORT.md) · [Evidence and reproduction](experiments/interrupted-recovery/README.md)

Can a recovery host use an independently recorded starting logical block address (LBA) to recover the exact week 25 SQLite snapshot after the week 26 writer stops halfway through its commit?

## Entry conditions

- Complete all four phases of [Munin reconstruction](MUNIN-RECONSTRUCTION.md) and pass their tests, including the large workload. Record the tested revision, script hashes, test output and fixture parameters. Stop if a required test is missing, skipped or failing.
- Use the actual unmodified `mARScom-backup` and `mARScom-restore` scripts, native Linux SQLite, Zstandard, SHA-256 and xorriso. Record kernel, filesystem, tool and libburn/libisofs versions. Use the existing general and aggregate synthetic workloads in separate private directories.
- Use only regular file-backed ISO images. No production data, physical devices, deployment, real alerts, JavaScript models or substitute writers. Keep instrumentation, run logs and artifacts outside the production tree. During execution make no commits or pushes.
- Run each backup with `./mARScom-backup --scheduled`, the matching `MARSCOM_PROFILE`, `MARSCOM_MODE=image`, `MARSCOM_COMPRESSION=zstd`, `MARSCOM_NOTIFY=journal`, private `RUNTIME_DIRECTORY` and absolute synthetic `MARSCOM_DATABASE` and `MARSCOM_TARGET` paths. Use the profile's normal image capacity. Report any space or rotation limit without silently changing it.

## Establish address selection and ground truth

1. On a separate three-session fixture for each profile, select session 2 by its TOC address. Require the second ID to be present and the third absent in that tree. Confirm the default tree has the third ID. Check an invalid address for fallback. Resolve ambiguous session selection before the long run.
2. Start a fresh image per profile. Advance the existing workload for 25 consecutive simulated weeks. Save every ID, exit status, verification log and TOC. Require one new verified session per week. Stop on a failed verification, unexpected rotation or missing session.
3. Save the week 25 TOC independently with `xorriso -no_rc -indev "stdio:$IMAGE" -toc -end`. Record the actual ISO session 25 sbsector in 2,048-byte sectors. Do not infer it from image size. Restore the clean backup and independently hash the uncompressed snapshot. Verify SQLite integrity and expected fixture contents.
4. Seal an external manifest with profile, archive ID, week, UTC time, backup ID, starting LBA, raw database size and SHA-256, compressed size and SHA-256, row counts and a digest of deterministically ordered expected records. General week 25 expects 12,950 rows. Derive aggregate counts independently from its fixture. Preserve a read-only, hashed 25-session master. Never use it as the writer target.
5. Make week 26 distinguishable. Hold its synthetic input constant across cases and record each generated ID. Complete a normal instrumented week 26 on a disposable copy. Verify the new session, then demonstrate that selecting week 25 excludes week 26 even though the latest tree may also contain the old ID.

## Measure the interruption

Use a fresh independent copy of the master for each case. Trace the real xorriso commit process and its threads externally, for example with a Linux ptrace supervisor. Identify the target by device and inode. Track descriptor duplication, file positions, successful write and positional/vector write returns, truncations and synchronization calls. Account for other mutation paths or mark coverage incomplete. Keep tracing out of the recovery runs.

- From the clean trace record the original EOF, net growth, changed ranges, earlier-sector rewrites, write order and total bytes accepted for the target. Count successful return lengths, including overlapping writes. Separate appended bytes from overwritten metadata. Report short writes and errors.
- For each profile target 10%, **50%** and 90% of the clean commit's cumulative accepted bytes. At the first syscall exit reaching the threshold, stop the writer threads and terminate only that test writer. Record the triggering offset, length, actual bytes, fraction, overshoot, concurrent writes, last completed sync and script exit. Confirm the real commit was in progress and did not finish. A completed append, preflight kill or later truncation is invalid evidence.
- If the trace exposes a distinct session metadata publication write, interrupt at its entry and report the offset and evidence identifying it. If it cannot be distinguished or intercepted, mark the case unavailable. Do not manufacture a torn write.
- After all writers exit, hash and preserve the interrupted image unchanged. Retain the full trace, stderr and timing. No repair, remastering or further append. Compare image hashes before and after recovery. Kernel-accepted bytes do not establish durable writes after power loss.

## Two independent recovery paths

Give each path a fresh isolated filesystem view with only the read-only interrupted image, manifest, restore script, required tools and empty output space. Exclude the live database, WAL, source snapshots, clean images, previous recoveries and inherited file descriptors. Disable network access. Prefer a separate recovery host when available and document the isolation actually achieved. Do not score a run that lacks isolation.

First capture ordinary listing and explicitly request week 25 even if listing fails. Log each status separately.

```bash
./mARScom-restore --image "$DAMAGED_IMAGE" --list
./mARScom-restore --image "$DAMAGED_IMAGE" "$BACKUP_ID" normal.db
```

In a second isolated view obtain the ID and LBA from the manifest. Select the session before acquiring the image on every invocation. Save the full tree listing and xorriso diagnostics to detect fallback. Check each command before continuing.

```bash
set -e
base="/mARScom/$BACKUP_ID"
xorriso -no_rc -load sbsector "$LBA25" -indev "stdio:$DAMAGED_IMAGE" -ls "$base" -end
xorriso -no_rc -load sbsector "$LBA25" -indev "stdio:$DAMAGED_IMAGE" -ls /mARScom -end
xorriso -no_rc -load sbsector "$LBA25" -indev "stdio:$DAMAGED_IMAGE" \
  -osirrox on -overwrite off \
  -extract_single "$base/snapshot.zst" snapshot.zst \
  -extract_single "$base/snapshot.zst.sha256" snapshot.zst.sha256 -end
./mARScom-restore snapshot.zst lba.db
```

For each restored database compare the raw byte count and SHA-256 to the independent manifest, require read-only SQLite `PRAGMA integrity_check` to return exactly `ok`, and verify counts and ordered record digest. Require all checks for a pass. Report correct bytes with ambiguous address selection separately. If both paths pass, the incremental benefit of the LBA remains unproven.

## Negative controls and evidence

On independent copies per profile, request week 25 using week 24's actual LBA and an out-of-range LBA. Record any fallback. Separately locate and corrupt a byte in the week 25 compressed file extent on a sacrificial copy, leaving its checksum unchanged. Record the offset and before/after hashes. Run both recovery paths against the corrupted copy. Never modify the preserved interrupted images. Unexpected acceptance blocks a positive conclusion.

Fill one row per profile and case, including controls. In the last two columns report ordinary and LBA results separately. Attach a per-run ledger with session addresses, measured bytes and percentages, image hashes, tool versions, isolation details, errors and evidence paths. Distinguish failed, invalid, unavailable and unrun cases.

| Profile | Interruption | Normal recovery | LBA recovery | SHA-256 | SQLite integrity |
| --- | --- | --- | --- | --- | --- |
| General | 50% | Pass | Pass | Match | ok |
| Aggregate | 50% | Pass | Pass | Match | ok |

The [report](experiments/interrupted-recovery/REPORT.md) has every case, the controls and the deviations from this plan.

Keep the last verified descriptor authoritative until a successor is independently verified. Review two-generation descriptor retention separately. File-backed xorriso can rewrite earlier sectors and emulate session history. These results cannot qualify physical media, firmware behavior, reload recovery or power-loss durability.
