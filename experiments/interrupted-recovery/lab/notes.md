## Scope and prerequisites

Munin only, ext4 scratch storage. Base 36efa6f. Eight files extracted from MUNIN-RECONSTRUCTION.md. Both executable scripts matched the stated lengths and were used unchanged. Their hashes are in versions. The handoff has no original revision hashes for byte identity with the lost checkout. The transcribed tests are partly reconstructed. Seven SQLite and nine optical tests passed separately. The full suite including both groups passed 55 tests with MARSCOM_LARGE_TEST=1. No skips. The handoff prose says eight SQLite tests but only seven are present. Disabled scheduling mode was also checked directly. Bash syntax, systemd unit verification and two UTC calendar iterations passed. No service was installed or activated.

## Inputs and verification

Each simulated week ran the real scheduled script in image mode with Zstandard and journal notifications. IDs reflect invocation time on Munin, not elapsed calendar weeks. General adds seven days of 50 80-byte rows and 24 128-byte rows per day. Aggregate uses the test's full 838,048 MSG and 8,736 TEL zero-filled rows with lengths 328 and 128. Starting in week 2, one MSG key advances to the next unused ID each week to distinguish snapshots without changing the row counts. The fixture tests volume and correctness. It cannot predict real compression or capacity.

The third session was used to demonstrate selection of the second tree. Each profile's manifest.json records verified IDs, ISO session starts in 2,048-byte sectors, master digest and expected database properties. An independent SQLite snapshot via the raw backup interface and a clean week 25 restore matched before changing the workload for week 26. The preserved master was never a week 26 target. The clean 26-session copy also verified selection of week 25 without week 26.

## Actual interruption

The external Linux ptrace supervisor (observer.c) runs the installed /usr/bin/xorriso. It passes non-commit calls straight through. Only the real commit is traced, following threads and matching file descriptors by device and inode. For each observed image write it logs thread, syscall, offset, request, kernel return and total accepted bytes. Linux x86-64 syscall 1 is write and 74 is fsync. The clean trace supplies the denominator. File growth alone misses overwrites. A fresh independent copy of the master was used per trial. SIGKILL was directed only to the writer at a syscall stop, with exit signal 9 and scheduled status 137. No post hoc truncation, repair or image synthesis.

The percentage cases stopped at the first completed write reaching the threshold. Metadata cases stopped before the first offset-zero write, between the two header writes, or after both but before the final fsync. General 90% coincides with the between-writes case. The metadata trigger was refined to offset zero after observing the clean general trace because ordinary payload writes start below the old EOF. The clean run had no kill trigger. Kernel-accepted writes include padding and rewritten header bytes. Counts cover traced operations, not device persistence. No claim of sub-syscall tearing or power loss.

## Isolation and controls

Each path ran in its own fresh Bubblewrap output directory with separate PID, mount, network, IPC and UTS namespaces, minimal device nodes, read-only system tools and libraries, the unchanged restore script and one read-only case image. Temporary files were in that case's workspace. No live database, WAL, prior snapshot, other recovered database or clean image was mounted. A non-root process performed recovery. Image SHA-256 was checked before and after. Tests used the same host and kernel.

Normal recovery listed IDs and explicitly restored the recorded week 25 ID. Directed recovery set -load sbsector before -indev, listed the requested path, extracted snapshot.zst and snapshot.zst.sha256 with the same selection and invoked the actual restore script. The requested -ls form treats -end as another filename in this version, producing a warning. A separate tree listing used -- to terminate arguments. Check that the files exist and require successful extraction. A zero listing exit alone also occurred for missing paths.

Both restored outputs had to match the independently recorded raw size and SHA-256. SQLite had to return ok from integrity_check and zero rows inconsistent with the fixture's ID domain, type and exact body. Primary key uniqueness and the expected count cover the full set. The wrong-address controls use the untouched midpoint image with the previous session address or 99,999,999. Their ordinary restore is an unaffected positive comparison. The corruption control flips one bit halfway through the compressed week 25 file on a separate copy of the midpoint image, using the extent reported by xorriso. Its checksum file is untouched.

## Limits

Regular-file ISO sessions emulate history using rewritable storage. An interrupted process leaves kernel cache contents accessible. The experiment does not model physical optical calibration, firmware, torn sectors, lost power, reload or cross-drive recovery. Session visibility alone cannot acknowledge a backup. Keep the independent last verified descriptor until the successor passes full verification.

## Payload boundary and publication

For both profiles the first week 26 write began 262,144 bytes before the previous EOF. The general 50% byte-count interruption came after the compressed file extent. To test interruption inside compressed data too, the payload runs targeted the nearest 32 KiB syscall boundary to the clean compressed file midpoint. The header updates were 32 KiB at offsets 0 and 32,768 after a data fsync. Between them the default tree still listed 25 IDs. After both writes but before the last fsync it listed 26 while the explicit LBA still selected 25. This reflects immediate kernel visibility only.

General clean week 26 compressed data starts at LBA 1,716. A separate payload cut matched the first 24,576 of 38,791 compressed bytes (63.35%) through the last completed write. The rest of the compressed file did not match.
Aggregate clean week 26 compressed data starts at LBA 55,476. A separate payload cut matched the first 2,220,032 of 4,425,428 compressed bytes (50.17%) through the last completed write. The rest of the compressed file did not match.

After recovery finished, an external cmp audit also matched all 26 interrupted-case restored databases and the four ordinary positive comparisons for the wrong-address controls against the independent snapshots. The recovery processes never had access to those references.

## Follow-up controls

A second run on 27 December 2026 rebuilt the experiment from the handoff in a separate Ubuntu 24.04 container (Linux 6.18, ext4, Python 3.13.18). Script hashes and the xorriso, SQLite and Zstandard versions matched Munin. All 55 tests passed. Every recovery and control outcome matched the results above. Fixture hashes and IDs are specific to each run. Evidence is in [reproduction.json](reproduction.json) and [reproduction-tests.txt](reproduction-tests.txt). The controls below come from this second run, not from Munin, and use lab/descriptor.py.

| Control | General | Aggregate |
|---|---|---|
| Zeroed main volume descriptor, normal recovery | Failed, exit 5 | Failed, exit 5 |
| Zeroed main volume descriptor, LBA recovery | Pass, exact match | Pass, exact match |
| Week 26 restored after its writer was killed before the final fsync | Pass, exact match | Pass, exact match |
| Next scheduled backup on each of seven interrupted images | Verified, week 25 intact | Verified, week 25 intact |

**The recorded LBA has a demonstrated benefit when the main descriptor is unreadable.** The control zeroes the 2,048 bytes at LBA 16 on a separate copy of the before-final-fsync image. Normal recovery stops because it cannot read the volume ID at LBA 0. The recorded address reads week 25's own session instead. This is synthetic damage to a regular file. No interruption tested here produced it, and it does not show how a physical disc or drive would behave.

**A listed session is not an acknowledged backup.** After both header writes the killed week 26 session was listed and restored exactly, although the script exited 137 and never reported verification. Only the "Recorded and verified" result acknowledges a backup.

The next scheduled backup succeeded on every interrupted image. The unpublished week 26 session was replaced in six cases, leaving 26 sessions. After both header writes it was kept, leaving 27.

## Deviations from the plan

- The manifest omits the archive ID, week number, UTC time, and compressed size and SHA-256. Compressed bytes were checked against the checksum file stored in the image.
- No digest of ordered records was computed. The full database SHA-256, exact row count and a check of every row against the fixture were used instead.
- The final cmp audit, original test output, per-week logs and evidence checksum list remain only on Munin. They cannot be checked from this branch. The second run covers the same comparisons by SHA-256.

## Review files

Each profile directory holds manifest.json, per-week wN.log and tocN, pilot listings, clean/trace and clean/toc. Each interruption directory has trace, writer.log, result.json and normal/LBA recovery logs and JSON. Wrong-address controls use the 50% case. Corruption offsets and digests are in corrupt/mutation.json. The compact review bundle omits large images, databases and executables. Originals and the full evidence checksum list stay under /scratch/codex-work/mars-week25/lab on Munin.
