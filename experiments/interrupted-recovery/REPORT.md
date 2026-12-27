# Week 25 recovery on Munin

Both recovery paths reproduced both week 25 databases at every interruption tested. The historical LBA worked. Ordinary restore also worked, so these trials do not establish an advantage over normal recovery. A later control with a damaged main volume descriptor did separate them. See [Follow-up controls](#follow-up-controls).

## Results

Bytes are cumulative successful write returns for the week 26 ISO target. The two path columns refer to the explicit week 25 ID. Hash and SQLite results cover both paths except where the wrong-address control deliberately blocks extraction.

| Profile | Interruption | Bytes | Normal recovery | LBA recovery | SHA-256 | SQLite integrity |
|---|---|---:|---|---|---|---|
| general | 10% target | 65,536 (12.50%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| general | 50% target | 262,144 (50.00%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| general | 90% target / between header writes | 491,520 (93.75%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| general | Inside compressed payload | 131,072 (25.00%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| general | Before header | 458,752 (87.50%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| general | Before final fsync | 524,288 (100.00%) | Pass (26 IDs) | Pass (25 IDs) | Match | ok |
| general | LBA 1472 | — | Pass | Rejected | Normal only | Normal only |
| general | LBA 99999999 | — | Pass | Rejected | Normal only | Normal only |
| general | Corrupted week 25 | — | Rejected | Rejected | Compressed mismatch | Skipped |
| aggregate | 10% target | 491,520 (10.00%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | 50% target | 2,457,600 (50.00%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | 90% target | 4,423,680 (90.00%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | Inside compressed payload | 2,326,528 (47.33%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | Before header | 4,849,664 (98.67%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | Between header writes | 4,882,432 (99.33%) | Pass (25 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | Before final fsync | 4,915,200 (100.00%) | Pass (26 IDs) | Pass (25 IDs) | Match | ok |
| aggregate | LBA 50944 | — | Pass | Rejected | Normal only | Normal only |
| aggregate | LBA 99999999 | — | Pass | Rejected | Normal only | Normal only |
| aggregate | Corrupted week 25 | — | Rejected | Rejected | Compressed mismatch | Skipped |

## Independent anchors

### General

- Week 25 ID `20261227T203342.637646547Z`. Raw database 1,392,640 bytes, 12,950 rows. SHA-256 `561f3eee119c0c71addf1508077a9765118fcbd747d059465804cab0a062baed`.
- ISO session starts (LBA 1st through 26th, units of 2,048 bytes) 32, 64, 96, 128, 192, 256, 320, 384, 448, 512, 576, 640, 704, 768, 832, 896, 960, 1024, 1088, 1152, 1216, 1280, 1376, 1472, 1568, 1664.
- Clean week 26 ID `20261227T203353.998402033Z`. Accepted 524,288 bytes. Image grew from 3,670,016 to 3,866,624 bytes. Master SHA-256 `a184984a35c7175d4f058e8452b49d7c0d884b9827661c67e6536d98ca0865b0`.
- Corruption control flipped bit 0 at byte 3,332,362.

### Aggregate

- Week 25 ID `20261227T203506.447861171Z`. Raw database 325,758,976 bytes, 846,784 rows. SHA-256 `ce63a537e67be7de0563540ce4daa8cef35cc46228e855f94dd492ad6316cace`.
- ISO session starts (LBA 1st through 26th, units of 2,048 bytes) 32, 2240, 4448, 6656, 8864, 11072, 13280, 15488, 17696, 19904, 22112, 24320, 26528, 28736, 30944, 33152, 35360, 37568, 39776, 41984, 44224, 46464, 48704, 50944, 53184, 55424.
- Clean week 26 ID `20261227T203524.142261500Z`. Accepted 4,915,200 bytes. Image grew from 113,770,496 to 118,358,016 bytes. Master SHA-256 `2f0cd4874a02049bf80e6aee576f1037c5dc5ad4507909ce7136a699a72848b7`.
- Corruption control flipped bit 0 at byte 111,235,959.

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

## Local versions and script hashes

```text
Linux 7.0.0-56-generic x86_64 GNU/Linux
xorriso 1.5.6 : RockRidge filesystem manipulator, libburnia project.

xorriso 1.5.6
ISO 9660 Rock Ridge filesystem manipulator and CD/DVD/BD burn program
Copyright (C) 2023, Thomas Schmitt <scdbackup@gmx.net>, libburnia project.
xorriso version   :  1.5.6
Version timestamp :  2023.06.07.180001
Build timestamp   :  -none-given-
libisofs   in use :  1.5.6  (min. 1.5.6)
libburn    in use :  1.5.6  (min. 1.5.6)
libburn OS adapter:  internal GNU/Linux SG_IO adapter sg-linux
libisoburn in use :  1.5.6  (min. 1.5.6)
Provided under GNU GPL version 3 or later, due to libreadline license.
There is NO WARRANTY, to the extent permitted by law.
3.45.1 2024-01-30 16:01:20 e876e51a0ed5c5b3126f52e532044363a014bc594cfefa87ffb5b82257ccalt1 (64-bit)
*** Zstandard CLI (64-bit) v1.5.5, by Yann Collet ***
sha256sum (GNU coreutils) 9.4
Python 3.12.3
GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu)
bubblewrap 0.9.0
gcc (Ubuntu 13.3.0-6ubuntu2~24.04.2) 13.3.0
ext4 (findmnt)
a58d7a36662294d989a922deb00848a27c0c84b744d9ddab385d88b09c279106  mARScom-backup
a7fd0342ce002bb4dcaaa4240e792cb51f6634f5fa0d8e0b666860977400a13f  mARScom-restore
```
