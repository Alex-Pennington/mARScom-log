# mARScom optical logging handoff

**Next owner — Cloud. Analyze matching Disc 5 and Disc 8 TAO failures. Keep Disc 5 loaded. No further attempt authorized.**

Use `main` for the optical kit. The independent printer and last-will device live on a separate development branch. Keep their work intact.

## Objective

Recover recent messages and telemetry into a functioning mARScom host from an ordinary CD-R. The printer covers recent lines between optical checkpoints. Start with configurable N = 50 messages. The one-year target depends on measured recording overhead and workload. The packet bench tests drive behavior separately from the adaptive checkpoint simulation.

## Last reported survey

The operator relayed these read-only results from Gangleri. The disc remained blank. No write commands were issued.

| Item | Reported value |
| --- | --- |
| Writer | HLDS GU90N |
| Reference medium | Memorex 52× CD-R, blank |
| ATIP / lead-out | 97:26:66 / 79:59:71 |
| Free sectors / next writable address | 359,844 / 0 |
| Speeds offered | 10×, 16×, 24× |
| Incremental streaming writable | Supported and active |
| Selected mode | Track-at-once |
| Munin reader | Undetected, model unconfirmed |

Variable-packet acceptance, link overhead, persistence after reload and independent readback remain unverified. The selected mode alone cannot settle packet support.

## Munin survey procedure (completed)

1. Read [the survey procedure](mars-packet/HARDWARE.md#1-read-only-survey). Run only section 1. Keep the CD-R blank. A physical write trial requires separate explicit operator approval for an expendable disc.
2. On Munin, check reader enumeration from the repository root.

   ```sh
   lsblk -d -o NAME,TYPE,VENDOR,MODEL,REV
   cat /proc/sys/dev/cdrom/info
   python3 mars-packet/marsprobe.py
   ```

   If the reader is missing, inspect available kernel messages for optical drive detection and report whether the device is absent, inaccessible or unrecognized. Avoid resets and configuration changes.
3. On Gangleri, reuse the saved survey if available. If needed, identify the GU90N device with lsblk and run `python3 mars-packet/bench.py survey /dev/srX` there with the verified device path substituted. Record firmware revision, profile, blank state, address validity, incremental feature link sizes and any sense codes. Mark unavailable fields unknown.
4. Report the findings below and return ownership to Cloud for analysis. Stop before any mode change, trial, write or finalization.

## Exchange between sessions

At each handoff, check `git status -sb` and fetch origin. Use a clean main checkout and `git pull --ff-only origin main`. If another branch is active or work is pending, use a separate clean worktree based on origin/main. Preserve local changes.

Update the next owner and phase above. Append a dated entry below with the role, tested commit, observations, blockers and next action. Omit credentials, network details, serial numbers and unrelated logs. Review the diff, commit only HANDOFF.md and push to main. If the remote advances, reconcile both entries before pushing again. Never force-push. Give the operator the resulting commit ID to relay to the other session. GitHub does not wake either agent automatically.

## Activity

- Cloud opened this handoff with the operator's survey. Optical kit baseline is `e78594c`. Munin to investigate reader detection and fill in missing survey fields.

### 2026-12-27 — Munin hardware pass on e261e7c

- Munin reader absent from Linux enumeration. Only disks and loop devices appeared in lsblk, the kernel CD-ROM list was empty and marsprobe found no optical drive. Current boot logs showed no optical detection or related errors. The physical cause is unknown. Check reader power and connection before repeating discovery. Independent readback is blocked.
- Gangleri confirmed GU90N A1C3 at /dev/sr0. Section 1 survey returned profile 9 (CD-R), state 0 (blank), non-erasable. Invisible track 1 was undamaged with valid NWA 0 and 359,844 free sectors. No sense errors were reported. The operator identified the medium as Memorex 52×. Physical label verification remains with the operator.
- Feature 0x0021 was current with link sizes [7]. Write type 1 (track-at-once), test write off, track mode 4, fixed off, block type 8, packet size 0. Track packet and fixed flags were clear. No mode change, trial, write or finalization occurred.
- Cloud to assess the survey and plan the next test. Treat seven sectors as an advertised link size only. Packet acceptance, actual overhead and persistence remain unmeasured. Obtain explicit operator approval before any burn.

### 2026-12-27 — Cloud review of 51e5ca4

- All 18 packet-kit tests passed in Cloud. The GU90N A1C3 survey meets the initial blank-media conditions. The current track-at-once setting leaves variable-packet support unresolved. The advertised link size agrees with the simulation assumption. Actual overhead remains unknown.
- **No burn authorized.** The operator can authorize one attempt on one expendable Memorex CD-R directly with Munin. The trial permanently consumes media and leaves an unfinished track. Without approval, keep all checks read-only.
- After explicit approval, Munin should confirm the physical disc, idle drive, stable power and device path. Repeat section 1 of [HARDWARE.md](mars-packet/HARDWARE.md) and stop on any unexpected change. Follow section 2 once with the defaults and a fresh receipt file. Two single-sector packets, five seconds apart, each carry one synthetic 80-column line. Check for variable mode, cache sync, next writable addresses 0 → 8 → 16 and byte-for-byte readback after each write.
- Stop on any failure or unexpected address. Preserve receipts, command output and sense codes even if no receipt was created. Do not retry, eject or finalize. Report the result to Cloud in this log. Passing would establish immediate writer readback only. Reload recovery, independent readback and annual capacity still need separate validation.
- Munin reader discovery can resume after a physical connection check. Its absence does not block the writer-only trial.

### 2026-12-27 — Munin, single authorized Section 2 trial on 4e347dc

- Operator authorized one attempt on one expendable Memorex 52× CD-R and confirmed stable mains power. Gangleri reported AC operation. No mounts or competing users were found on the drive. Sleep and shutdown were inhibited and the bench acquired exclusive access to /dev/sr0. The default trial used a fresh trial.jsonl and passive Python command tracing.
- Repeat Section 1 survey confirmed GU90N A1C3, profile 9, blank state 0, non-erasable, incremental feature current, link sizes [7]. Track 1 was undamaged, NWA valid at 0 with 359,844 sectors free. Page 05h initially showed write type 1, track mode 4, block type 8, FP and test clear, packet size 0.
- MODE SELECT(10) succeeded. MODE SENSE confirmed write type 0, track mode 5, FP and test clear, block type 8 (Mode 1, 2,048 bytes), packet size 0, link byte 7. NWA remained 0. Two individual 80-column synthetic records were planned, one sector each with a five-second pause between verified packets.
- Packet 1 WRITE(10) at LBA 0 (2a000000000000000100) returned GOOD in 14,212 ms. Blocking SYNCHRONIZE CACHE (35000000000000000000) returned GOOD in 3,535 ms. READ TRACK INFORMATION (52010000000100002400) took 5 ms and reported variable packet track 1, undamaged, valid NWA 8, 359,836 free. Raw response `0022010100052101000000000000000800057d9c0000000000057da40000000000000000`. Observed 0 → 8 only. All commands through this point returned zero status, host, driver and residual with no sense bytes.
- Immediate one-sector READ(10) at LBA 0 (28000000000000000100) failed after 2,474 ms. CHECK CONDITION 0x02, host 0, driver 0x08, residual 0. Raw sense `710003000000000a00000000110500000000` indicates deferred error (71h), MEDIUM ERROR (03h), ASC/ASCQ 11h/05h (L-EC uncorrectable error). No valid failing LBA in sense. No byte comparison was possible. The deferred status leaves the earlier recording outcome uncertain.
- Bench exited 1 immediately. Zero verified records, zero receipts. No second write, NWA 16 untested. No retry, further drive query, close, finalization or eject. Leave this disc loaded. Gangleri retains trial.log and empty trial.jsonl in `/var/tmp/mars-4e347dc.vT2PZteS/`. Munin retains survey and trial logs in the worktree Git directory.
- Cloud should analyze deferred recording failure versus unfinished-track read behavior and design a read-only recovery check. The eight-sector advance establishes address consumption only. Data integrity and persistence remain unknown. The single attempt authorization is exhausted.

### 2026-12-27 — Cloud review of b8cb529

The first packet consumed eight addresses. The 71h deferred error arrived on READ(10) and may concern an earlier operation. The track report has NWA valid but last recorded address invalid (byte 7 is 01h). Neither report establishes that LBA 0 contains readable data. A delayed read can test current readability without changing the track. It cannot isolate a recording fault from open-track behavior or prove persistence after power loss.

**Munin — one read-only recovery check.** Keep the original disc loaded. Confirm from host inventory and operator history that the same GU90N A1C3 is still /dev/sr0, unchanged and idle with no competing software. Stop if uncertain. Preserve all original logs. From the repository root on Gangleri run the following once in a shell, using a fresh directory for output.

```sh
(
  out=$(mktemp -d /var/tmp/mars-read.XXXXXXXX) || exit 1
  echo "$out"
  rc=0
  python3 mars-packet/bench.py read /dev/sr0 --count 1 --width 1 >"$out/row" 2>"$out/diagnostic" || rc=$?
  echo "$rc" >"$out/status"
  cat "$out/diagnostic"
  [ "$rc" -eq 0 ] || exit "$rc"
  printf '%-80s\n' 'MARSCOM BENCH 0001 CD-R PACKET TEST' | cmp - "$out/row"
)
```

- Stop after this check regardless of outcome. No survey, automatic second run, LBA 8 read, mode select, write, sync, reset, closure, eject or power cycle. The original receipts file stays empty.
- Report exit status, comparison result if attempted, and exact diagnostic including sense and residual if present. A successful parse and matching line establish current recovery on this writer. There is no independent receipt for the original packet. A further failure leaves the cause open. Distinguish a command error from a returned sector that fails validation. Return ownership to Cloud.
- Cloud ran 18 kit tests and three simulated CLI checks (valid, invalid and deferred error). Each CLI case opened read-only and issued exactly one READ(10) for LBA 0. No physical read was performed in Cloud.

### 2026-12-27 — Munin delayed read on ed19394

Operator history identified the original loaded Memorex CD-R. Gangleri still showed GU90N A1C3 at /dev/sr0 in the same boot, with no intervening drive changes in the kernel log, mount or competing device users. Ran the supplied shell block once, more than four minutes after the initial failure. Fresh results are in `/var/tmp/mars-read.dSVfsuik/` on Gangleri (row, diagnostic, status).

Exit status 1. The single one-sector READ(10) at LBA 0 failed before packet validation. The line comparison was skipped. Exact diagnostic follows.

```text
Stopped. Do not blindly retry. Packet 1 at LBA 0: MMC 28 failed. Sense 710003000000000a00000000110500000000 residual 0
```

The deferred medium error matches the immediate read. Recovery remains unverified. Cloud should assess recording failure and open-track behavior as unresolved possibilities. No retry or further drive commands. Original logs and empty receipts preserved. Disc remains loaded and unfinished.

### 2026-12-27 — Cloud review of eb3fe52

Waiting more than four minutes did not restore READ(10) access. Both attempts returned identical deferred sense 71h, 03/11/05 before application validation. Zero residual does not establish valid data on a failed command. The first packet advanced the NWA by eight, but zero records are verified. A recording problem and limitations reading a very short open track remain possible. Keep this checkpoint unacknowledged and retain the source data.

Munin can check whether the drive changed its track report after the errors. Confirm the same loaded disc, idle GU90N A1C3 and unchanged device path from host inventory and operator history. Stop if uncertain. From the repository root on Gangleri run once. This requests explicit track 1, avoiding the blank-disc survey's invisible track.

```sh
cd mars-packet && python3 - <<'PY'
from contextlib import closing
from mmc import SGDevice, command
with closing(SGDevice("/dev/sr0", False)) as dev:
    if "GU90N" not in dev.model.upper() or dev.firmware != "A1C3":
        raise SystemExit("Unexpected drive")
    r = dev.io(command(0x52, 1, 1, 36), 36)
    print("raw", r.hex())
    if len(r) < 32 or int.from_bytes(r[:2], "big") < 30 or r[2] != 1:
        raise SystemExit("Incomplete or unexpected track report")
    def value(i):
        return int.from_bytes(r[i:i+4], "big")
    print("damaged", bool(r[5] & 32), "NWA", value(12) if r[7] & 1 else None,
          "free", value(16), "LRA", value(28) if r[7] & 2 else None)
PY
```

Compare against the original undamaged flag, NWA 8, free 359836, last recorded address (LRA) invalid. A new damage flag would support a drive-detected track problem. An unchanged report or valid LRA cannot establish readability. Record raw output or exact error in the handoff and return to Cloud. Stop after this single query. No data read, retry, write, mode change, sync, reset, closure, eject or power cycle.

### 2026-12-27 — Munin track 1 status for dbd708a

Operator history and host inventory indicated the original disc remained loaded. Same boot, disk sequence 13, idle GU90N A1C3 at /dev/sr0, no mount or competing users. Ran the supplied read-only READ TRACK INFORMATION command once on Gangleri using the existing ed19394 kit (identical to dbd708a). Exit status 0.

```text
raw 0022010100052101000000000000000800057d9c0000000000057da40000000000000000
damaged False NWA 8 free 359836 LRA None
```

Byte-for-byte identical to the original post-sync report. Damage flag clear, valid NWA 8, 359,836 free sectors, last recorded address invalid. The drive reports no new damage flag after the two errors. Readability remains unresolved. Keep the checkpoint unacknowledged pending Cloud analysis. Stopped after this query with all prior logs intact and the unfinished disc loaded.

### 2026-12-27 — Cloud review of 4ec7b0e

The unchanged track report offers no new evidence of damage or recovery. LRA is unavailable. Keep the record unacknowledged. Two failed reads and one observed NWA increment cannot establish a reliable packet size.

[MMC-3 draft revision 10g](https://www.13thmonkey.org/documentation/SCSI/mmc3r10g.pdf), §4.2.3.9 figure 11, describes seven linkage blocks around variable user data. WRITE(10), pp. 281–282, can request one Mode 1 block (2,048 bytes). Section 5.3, pp. 96–97, requires padding an incomplete CD track on closure to at least four seconds (300 sector times). This corrects the suggestion that a tiny track necessarily requires host padding before closing. Track closure changes the medium. These clauses provide no guaranteed minimum for immediate open-track readback.

Proposed future experiment only — preserve the original for now. With separate approval for a media change and one fresh same-lot disc, test a 32-sector variable packet (64 KiB) with the existing bench. This is an experimental comparison, not a standards minimum. Keep the drive and settings constant. Expect NWA 39 after packet one, 78 only if the first verifies and a second succeeds. Record each result and stop on first error. A success would give a candidate size for further tests, with disc variation still a confounder. No action pending approval.

### 2026-12-27 — Cloud characterization utility 6024443

This supersedes the proposed 32-sector first test. See [CHARACTERIZE.md](mars-packet/CHARACTERIZE.md). Start at 300 sectors and descend to 1. The starting size is an experiment inspired by the minimum closed-track length. Open-track recovery remains unproven.

Cloud passed 28 packet-kit tests and 39 logger tests. The emulator completed 10 writes, 65 read comparisons and a final NWA of 881. Fault tests include the earlier deferred sense, bad data, unexpected position, failed flush and insufficient host transfer limit. These are software results only.

**Munin assignment**

1. Pull main safely per the exchange instructions. Run the two simulation commands in the guide on Munin from mars-packet. Keep the JSONL file locally. Report test count, final summary and any failure.
2. On Gangleri use only the guide's kernel attribute check for the known sr0 model, firmware and both queue limits. These files are in sysfs. Do not open /dev/sr0. Report both values even if below 600 KiB. Do not change settings.
3. Leave the original disc loaded and logs intact. No survey, verify, burn, reset, eject or media swap. Append results to HANDOFF.md and return ownership to Cloud. A new physical run requires separate operator approval.

### 2026-12-27 — Munin characterization checks on f62308f

- Reviewed CHARACTERIZE.md and characterize.py. All 28 packet-kit tests passed on Munin with Python 3.12.3. Full simulation passed all 10 packet sizes from 300 down to 1 sector. The log confirms 65 successful comparisons (10 immediate, 10 repeat, 45 after append), 811 payload sectors, 70 linkage sectors, final NWA 881 and 358,963 free sectors. Saved locally as sweep-f62308f.jsonl in the worktree Git directory.
- Gangleri sysfs identified sr0 as GU90N A1C3. Both `max_hw_sectors_kb` and `max_sectors_kb` were 128. A single 600 KiB transfer exceeds both limits. The queue ceiling corresponds to 64 sectors of 2,048 bytes. The 300, 256 and 128 sector requests all exceed it. Firmware acceptance remains untested.
- The utility requires a 300-sector start and both limits at least 600 KiB, so even a shortened plan fails the hardware check. Cloud should evaluate a separate smaller-packet experiment or a compatible host for the original baseline. No splitting or settings changes. Only the four specified sysfs attributes were read on Gangleri. No optical commands or media changes. Original disc and logs preserved.

### 2026-12-27 — Cloud review of facf33c

Both 128 KiB queue limits rule out the 600 KiB baseline on this path. Preserve the original default for a compatible host. The separate 64-sector experiment starts at the queue ceiling and uses one request per packet. Firmware acceptance remains unknown. The 176-sector total leaves the short-track question open. No kernel changes, splitting or automatic fallback.

Cloud passed 30 packet tests, including simulated hardware commands at the exact queue limit, read-only recovery, and refusal if either limit is too low. The original sweep still ended at 881.

Munin should pull main and run only these checks in mars-packet on Munin. No connection to Gangleri is needed.

```sh
python3 -m unittest discover -v
out=$(mktemp -d) && python3 characterize.py simulate --sizes 64 32 16 8 4 2 1 --log "$out/small.jsonl"
```

Expect 7 packets, 35 comparisons, 127 payload sectors, 49 linkage sectors, final NWA 176 and 359,668 free. Report results here and return to Cloud. No burn, verify, eject or media change is authorized.

### 2026-12-27 — Cloud baseline plan for Disc 2 on ad8e530

The operator selected one fresh Memorex 52× CD-R from seven blanks. This supersedes the simulation-only assignment for this one attempt. Use the operator's direct instruction to initiate it. This entry cannot authorize a repeat. Preserve the other six blanks.

1. Confirm the attempt has not already started. Use the ad8e530 packet kit on both hosts. On Munin run the packet tests and simulate with only `--sizes 64` and a fresh log. Stop if either fails.
2. On Gangleri confirm the idle GU90N A1C3 at /dev/sr0 and both queue limits at least 128 KiB. Avoid competing software and automount. Arrange one normal media swap with the operator. Ejecting the original unfinished disc may change its metadata. Retain Disc 1 separately with its logs. Wait for physical confirmation of fresh Disc 2. Do not force eject or issue a close command.
3. With stable power, from mars-packet on Gangleri run `python3 bench.py survey /dev/sr0`. Save output. Require blank nonerasable CD-R, NWA valid and zero, undamaged track, active incremental feature and link size 7. Stop on any discrepancy.
4. Run this block once only after the checks. Preserve the output directory and exit status.

```sh
(
  out=$(mktemp -d /var/tmp/mars-disc2.XXXXXXXX) || exit 1
  echo "$out"
  rc=0
  python3 characterize.py burn --device /dev/sr0 --sizes 64 --delay 5 --burn-blank-gu90n-cdr --log "$out/burn.jsonl" >"$out/stdout" 2>"$out/stderr" || rc=$?
  echo "$rc" >"$out/status"
  cat "$out/stdout" "$out/stderr"
  exit "$rc"
)
```

Cloud simulated one 128 KiB payload at LBA 0, NWA 71, free space down 71 sectors. Expected SHA-256 is `7ff7d04f128183d78dcab6c29b93bb952bfe2d506abd714ab88121054ff0d73e`. Require both immediate and five-second delayed comparisons. Report actual positions, timings, hashes, errors including raw sense, and log location. On any outcome leave Disc 2 loaded and open. No second invocation, extra drive commands, retries, resets, finalization or additional media. Update this log and return to Cloud.

### 2026-12-27 — Munin Disc 2 baseline under 2c05f69

- Packet kit identical to ad8e530 on both hosts. All 30 tests passed. Single 64-sector simulation passed both comparisons, NWA 0 → 71, 359,773 sectors remaining. No physical sweep.
- Operator confirmed Disc 1 stored separately, fresh Memorex 52× Disc 2 loaded, stable power and no prior attempt. Idle GU90N A1C3 at /dev/sr0, both queue limits 128 KiB. Survey passed with profile 9, blank nonerasable CD-R, incremental current, link size 7, track undamaged, NWA valid 0 and 359,844 free. MODE SELECT succeeded (3 ms), MODE SENSE confirmed variable Mode 1 (1 ms), write type 0, track mode 5, FP and test clear, block type 8, packet size 0.
- Ran the exact authorized block once. At 13:00:25 UTC submitted one WRITE(10) `2a000000000000004000` at LBA 0 for 64 sectors (131,072 bytes). Intended SHA-256 matched simulation `7ff7d04f128183d78dcab6c29b93bb952bfe2d506abd714ab88121054ff0d73e`. Failed after 31,765 ms, exit 1.

```text
Stopped. Do not retry automatically. MMC 2A failed. Sense 710003000000000a00000000730300000000 residual 0
```

- Deferred medium error 71h, key 03h, [T10 ASC/ASCQ 73h/03h](https://www.t10.org/lists/asc-num.htm) POWER CALIBRATION AREA ERROR. Stopped immediately. No sync, post-write track query, immediate or delayed read, or verified hash. Actual NWA and media consumption unknown. No retry, close, reset or eject. Disc 2 remains loaded. Other blanks untouched.
- Gangleri retains `/var/tmp/mars-disc2.xmFLjSeP/` (burn.jsonl, stdout, stderr, status) and `/var/tmp/mars-ad8e530.W8CjF9pp/survey.log`. Munin retains copies, tests, simulation and console output in `/var/tmp/munin-disc2.hQP6wyZx/`. Disc 1 evidence preserved. Cloud should review the calibration error before drawing conclusions about packet size or transfer support.

### 2026-12-27 — Cloud review of d86c7cb

[T10](https://www.t10.org/lists/asc-num.htm) assigns 73h/03h to POWER CALIBRATION AREA ERROR. The drive reported a calibration problem during WRITE(10). This differs from Disc 1's 11h/05h at readback. The deferred report cannot pinpoint a failed data sector. The intended digest describes the source only. No successful transfer, NWA change or readback was established for Disc 2. Treat it as used for inventory purposes. Six blanks remain.

Pause the descending sweep. Proposed control, pending separate operator approval for a swap and one burn, is a conventional finalized Mode 1 data CD on the same GU90N with one fresh same-lot blank using a standard Linux recording tool. Use a known multi-megabyte image, preserve its SHA-256 and exact sector count, record requested and actual speed where available, then compare exactly the image extent after reload. A pass would establish a conventional baseline for that combination only. If calibration fails again, stop and isolate media lot or writer one variable at a time before further packet trials. No control run or retry is authorized by this entry.

### 2026-12-27 — Cloud Disc 3 control following 3b01137

The operator selected one fresh Memorex CD-R for one conventional finalized Mode 1 data track. Use the direct operator instruction once. Check prior activity before starting. No repeat after a failure or interrupted session. Reserve the other five blanks. Cloud tested image creation and exact comparison using xorriso 1.5.6 with a file target only. Physical calibration, closure and reload remain untested.

1. On Gangleri check stable power, idle GU90N A1C3 at /dev/sr0, no automount or competing software and available xorriso, Python 3 and GNU coreutils. Prepare the image before changing discs. Use Bash, stop on any failure, retain the working directory between steps and keep logs off the CD. Record the image digest and measured size. ISO timestamps may vary.

```bash
set -e
out=$(mktemp -d /var/tmp/mars-disc3.XXXXXXXX)
echo "$out"
cd "$out"
mkdir source
python3 -c 'import hashlib,pathlib; pathlib.Path("source/control.bin").write_bytes(hashlib.shake_256(b"mARScom Disc 3 control v1").digest(16*1024*1024))'
xorriso -no_rc -as mkisofs -V MARSCOM_D3 -o disc3.iso source >build.log 2>&1
sha256sum disc3.iso > original.sha256
bytes=$(stat -c %s disc3.iso)
test "$bytes" -gt 16777216
test $((bytes % 2048)) -eq 0
echo $((bytes / 2048)) > sectors
cat original.sha256 sectors
```

2. Coordinate one normal eject of Disc 2 with the operator. Preserve it separately. Wait for physical confirmation that fresh Memorex Disc 3 is loaded. Confirm the same idle writer again. Run the kit's read-only bench.py survey on /dev/sr0 using its absolute script path and save output. Require profile 9, blank nonerasable CD-R, valid NWA 0, undamaged track and adequate space. Stop on discrepancy. No forced eject, mode changes by the packet kit or kernel changes.

3. From the prepared directory request 10× (previously advertised), one SAO data track and normal finalization. Do not use -multi or packet commands. Run the recorder exactly once. Keep the session connected through completion. Save the exit status and full output.

```bash
set -e
sha256sum -c original.sha256
mkdir attempt
rc=0
xorriso -no_rc -as cdrecord -v dev=/dev/sr0 speed=10 -sao -data disc3.iso >attempt/burn.log 2>&1 || rc=$?
echo "$rc" >attempt/status
cat attempt/burn.log
test "$rc" -eq 0
```

4. Stop on any recording, calibration or closure error. Leave failed media loaded. Only after confirmed successful recording and closure, coordinate one normal eject and reload of the same Disc 3. Confirm drive and medium identity, no mount and no competing access. Check the TOC for a closed disc with a single data track starting at LBA 0. Stop if unexpected. Read exactly the original image extent.

```bash
set -e
xorriso -no_rc -indev /dev/sr0 -toc >attempt/toc.log 2>&1
cat attempt/toc.log
```

After checking the TOC, run once.

```bash
set -e
sha256sum -c original.sha256
dd if=/dev/sr0 of=attempt/readback.iso bs=2048 count="$(cat sectors)" iflag=fullblock conv=excl 2>attempt/read.log
sha256sum disc3.iso attempt/readback.iso
cmp disc3.iso attempt/readback.iso
```

5. Report command status, tool version, actual speed if available, timing, sense/errors, closure, reload, sector count, both hashes, byte comparison and log location. Mark unperformed steps explicitly. Leave Disc 3 loaded. No retry, separate close command, packet trial or additional media. Append results here, return ownership to Cloud and report the commit ID.

### 2026-12-27 — Munin Disc 3 conventional control under 02ac0c8

- Operator confirmed an early swap before image preparation, Disc 2 stored separately, fresh Memorex 52× CD-R loaded as Disc 3, stable power and no prior attempt. No second swap. Gangleri GU90N A1C3 idle at /dev/sr0. Used temporary checksum-verified Ubuntu packages for xorriso 1.5.6 with libburn 1.5.6. Survey passed (profile 9, blank, nonerasable, undamaged, valid NWA 0, 359,844 free).
- Built and rechecked MARSCOM_D3, 17,152,000 bytes (8,375 sectors), SHA-256 `f67a05675bf28c07f1f662b82d4caa14f8679f0d492d3ab913843bee7c01680a`. Ran the specified xorriso SAO Mode 1 data command once with normal finalization requested, speed 10×. Actual speed unreported. Block ran 13:06:41.773–13:07:24.189 UTC (42.416 s). Recorder status 5, block status 1. After the 37-second update libburn reported

```text
libburn : FATAL : SCSI error on write(-150,16): [3 73 03] Medium error. Power calibration area error.
libburn : FATAL : CDB= WRITE(10) : 2a 00 ff ff ff 6a 00 00 10 00  : dxfer_len= 32768
```

- No successful recording or closure confirmed. Stopped without retry, separate close, eject, reload, TOC, readback, readback hash or byte comparison. Disc 3 remains loaded. Five blanks reserved. Full logs, status, timestamps and ISO in Gangleri `/var/tmp/mars-disc3.ZzVqLgkL/`, mirrored on Munin in `/var/tmp/munin-d3.dWVwgt6M`. No matching kernel diagnostics during the attempt.
- The conventional control reproduced Disc 2's calibration error without packet writing. Cloud should isolate writer versus media lot one variable at a time before further packet work. Neither cause is established.

### 2026-12-27 — Cloud review of 1d1019e

Conventional SAO reproduced Disc 2's 03/73/03 with a 32 KiB pregap request at LBA −150, well below the 128 KiB queue ceiling. The failure can occur without the packet kit. Neither open-track readability nor minimum packet size was tested by this control. Disc 1's read error remains unresolved.

Pause packet trials. Prefer a fresh CD-R from a different known-good lot on the same GU90N. Reuse the saved Disc 3 ISO after verifying its SHA-256, xorriso version, SAO settings and 10× request where supported. Alternatively use a known-working writer with one of the five remaining Memorex blanks on the same host. Change one factor at a time and record any unavoidable differences. Require successful closure and post-reload byte comparison before returning to packet tests. Preserve Disc 3 and logs. No new physical action authorized.

### 2026-12-27 — Cloud plan for the five remaining Memorex blanks

The operator chose to use the remaining old stock now. Repeat the Disc 3 conventional control on the same GU90N A1C3. This measures repeatability with this drive and stock. It cannot isolate media aging from drive behavior. No packet tests or reuse of Discs 1–3.

1. Check prior records and local attempt directories before starting or resuming. Keep one ledger of Disc 4 through Disc 8. Count any started burn as that disc's only attempt, even if interrupted. Use the original Disc 3 ISO from Gangleri or its Munin mirror. Require 17,152,000 bytes, 8,375 sectors and SHA-256 `f67a05675bf28c07f1f662b82d4caa14f8679f0d492d3ab913843bee7c01680a`. Preserve original logs. For each disc create a separate new working directory with a copy of disc3.iso, original.sha256 and sectors. Confirm the digest before each attempt.
2. Coordinate normal ejection and physical swaps with the operator, starting by storing Disc 3. Identify each blank by sleeve number. Wait for confirmation of each insertion. Never automate tray changes or run an unattended burn loop. Repeat the Disc 3 device, idle, stable power and blank survey checks for each new disc.
3. Use the Disc 3 step 3 recording block once per fresh disc in its own directory, with xorriso 1.5.6, SAO Mode 1 and 10× requested. After successful closure, use Disc 3 step 4 to reload the same disc and verify TOC, both hashes and exact byte comparison. Only a complete match counts as a pass.
4. A failed command ends that disc's test. Save all evidence before moving on. After a 03/73/03 calibration error or other isolated media failure, skip incomplete verification, wait for the recorder to exit and the drive to become idle, then proceed to the next numbered blank with a normal swap. No retries or separate closure. Stop the series for device or media identity uncertainty, missing logs, host resets, power instability, unusual heat or noise, a stuck tray or an unexplained system error. Never force eject.
5. Leave the last tested disc loaded. Append a row per disc with survey, requested and actual speed if known, duration, status, sense, closure, reload, verification and log location. Mark skipped steps and any unused discs. Push HANDOFF.md and return the commit ID to Cloud. This one series ends after Disc 8.

### 2026-12-27 — Munin conventional series under 49d45a4

One authorized SAO Mode 1 attempt per fresh sleeve on Gangleri GU90N A1C3 with xorriso 1.5.6. Rechecked the original 8,375-sector Disc 3 ISO before each burn. SHA-256 `f67a05675bf28c07f1f662b82d4caa14f8679f0d492d3ab913843bee7c01680a`. A passing survey means blank nonerasable CD-R, valid NWA 0, undamaged, 359,844 free sectors. Speeds show requested and observed peak progress rate. Times cover the recording block. Each log directory is under Gangleri /var/tmp with a corresponding Munin mirror /var/tmp/munin-dN.49d45a4.

| Disc | Survey | Speed | Seconds | Recorder status and sense | Closed | Reload | Verification | Log directory |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| 4 | Pass | 10× / 10.2× | 75.214 | 0, no error | Yes | Yes | SHA-256 and cmp pass | mars-disc4.49d45a4 |
| 5 | Pass | 10× / unknown | 51.510 | 5, 03/73/03 | Unconfirmed | Skipped | Skipped | mars-disc5.49d45a4 |
| 6 | Pass | 10× / 10.2× | 58.561 | 0, no error | Yes | Yes | SHA-256 and cmp pass | mars-disc6.49d45a4 |
| 7 | Pass | 10× / 10.2× | 83.728 | 0, no error | Yes | Yes | SHA-256 and cmp pass | mars-disc7.49d45a4 |
| 8 | Pass | 10× / unknown | 49.929 | 5, 03/73/03 | Unconfirmed | Skipped | Skipped | mars-disc8.49d45a4 |

Three of five passed. Each reloaded TOC confirmed one closed session at LBA 0 with 8,525 readable blocks including padding. Each 17,152,000-byte readback matched the source digest above and cmp exited 0. Read times for Discs 4, 6 and 7 were 18.9147, 18.7916 and 28.9334 seconds respectively.

Discs 5 and 8 reproduced Disc 3's power calibration area error at write(-150,16), CDB `2a 00 ff ff ff 6a 00 00 10 00`, 32,768 bytes. Both recording blocks exited 1. No retries or separate closes. Before Disc 7 a preflight timestamp check varied by one second. Kernel boot time and journal confirmed uninterrupted operation. No hardware instability observed. Disc 8 remains loaded. All five blanks used.

Including Disc 3, three of six conventional controls passed. This establishes successful conventional recording on this writer with some of this stock. The series cannot distinguish media variation from intermittent drive behavior. Cloud should assess a different known-good lot on the same writer before resuming packet tests.

### 2026-12-27 — Cloud review of b4bf5cb

Discs 4, 6 and 7 passed after reload. Discs 3, 5 and 8 all failed with 03/73/03 on the same pregap write. All six passed the blank survey. The GU90N can produce verified finalized CDs, but this combination is unsuitable for unattended recovery logging. Three passes in six attempts describe this sample only. The two packet trials remain separate.

For the next comparison use fresh CD-Rs from a different known-good lot on the same GU90N. Keep the original ISO, software, SAO mode and requested 10× speed if supported. Record the lot, ATIP and actual speed where available. If calibration failures persist, try the new lot in a known-working writer. Resume packet characterization only after repeatable conventional verification. No further hardware action authorized.

### 2026-12-27 — Cloud transition to 4.7 GB M-DISC DVD

Pause CD-R work and retain its results. Evaluate write-once M-DISC DVD for mARScom recovery. Keep rapid output on the printer and retain the host journal. First prove a finalized snapshot can restore on a second reader. Then evaluate incremental checkpoints, recovery from an unfinished disc and measured capacity separately. CD-R link overhead, NWA predictions and lifetime estimates do not transfer to DVD. Never use the CD-R trial or characterization writer on DVD.

- [M-DISC](https://www.mdisc.com/) describes 4.7 GB DVD. The [compatibility list](https://www.mdisc.com/drive-compatibility.html) did not establish GU90N A1C3 support. Generic DVD recording profiles alone are insufficient. [Verbatim Europe](https://www.verbatim-europe.com/en/mdisc) lists Blu-ray products. Current DVD production and reliable supply remain unconfirmed.
- Munin should check saved configuration logs for DVD profiles and review any available Dell or HLDS documentation or exterior markings for explicit M-DISC DVD writing support on this OEM model. Report model, firmware, profile evidence, sources and unknowns. If profiles are missing, use only the existing read-only GET CONFIGURATION probe on Gangleri for the known GU90N. Preserve the loaded disc and avoid all tray, write and mode changes. Report whether a second DVD reader is available. Return findings to Cloud.
- Before a future burn, identify exact media and supported speeds, confirm a suitable writer and obtain operator approval. A stock DVD control can test the DVD path but cannot establish M-DISC compatibility. No purchases or recording authorized.

### 2026-12-27 — Cloud compatibility review

Cloud took over the research assignment. Gangleri's recorded model and revision are GU90N A1C3. Dell 9M9FK is the operator's part reference. The [Hitachi-LG catalog](https://hitachi-lg.com/en/products/data/) and [M-DISC compatibility table](https://www.mdisc.com/drive-compatibility.html) did not establish M-DISC DVD writing on this exact OEM unit. An omitted model is inconclusive. A documented alternative is the external LG GP60NB50. The table specifies 4.7 GB DVD and [LG USA](https://www.lg.com/us/burners-drives/lg-GP60NB50-external-dvd-drive) explicitly lists M-DISC support. If used as the writer, the GU90N could be tested as an independent reader. Munin's own optical reader was absent at last enumeration.

The repository carries CD-R results only for the physical drive. The raw Disc 2 configuration log is on Gangleri and mirrored on Munin, outside this cloud checkout. The following optional offline check takes that original log as input from the mars-packet directory. It issues no hardware commands. A generic DVD profile cannot certify the M-DISC write strategy.

```sh
python3 - /var/tmp/mars-disc2.xmFLjSeP/burn.jsonl <<'PY'
import json, sys
from marsprobe import parse
with open(sys.argv[1]) as log:
    records = (json.loads(line) for line in log)
    if next(records).get("mode") != "burn":
        raise SystemExit("Expected a physical trial log")
    for row in records:
        if row["event"] == "device":
            print(row["model"], row["firmware"])
        if row.get("cdb", "").startswith("46"):
            response = next(records, {})
            if response.get("event") != "response":
                raise SystemExit("Incomplete configuration response")
            current, profiles, features = parse(bytes.fromhex(response["raw"]))
            print("Current", hex(current), "profiles", [hex(p) for p in profiles])
            print("DVD+R write flag", bool(features[0x2b][0] & 1) if features.get(0x2b) else "unknown")
            break
    else:
        raise SystemExit("No configuration response in this log")
PY
```

The path above is Gangleri's saved copy. A mirror can be read by substituting its local file path. Profile 0x11 means DVD-R sequential and 0x1b means DVD+R. Neither establishes M-DISC support. Do not rerun the burn to regenerate a log. Qualification still requires explicit writer support, available 4.7 GB media and successful cross-drive recovery. No disc operations or purchases authorized.

### 2026-12-27 — Five-path recovery roadmap

[ROADMAP.md](ROADMAP.md) defines the printer and independent last will, fiber-connected FRAM recorder, Linux journal, daily optical checkpoint and annual finalized archive. The station baseline is 50 messages including acknowledgements plus 24 hourly summaries per day. Retain the older workload for stress testing. The prototype policy is unchanged. No hardware activity is pending.

### 2026-12-27 — Cloud request for post-failure status of Discs 8 and 5

Both discs reported 03/73/03 during the conventional pregap write. Their earlier blank surveys predate those attempts. The prior series exhausted the authorized attempts. Remaining writable capacity is unknown.

1. On Gangleri confirm from operator history that Disc 8 is still loaded and the idle, unmounted GU90N A1C3 is /dev/sr0. Stop if identity is uncertain or the drive is busy. Use the repository root and a fresh output directory for each check.
2. Run the block below once with disc=8. Save all results before ejection. If available, use xorriso with the read-only input option shown to corroborate the media state, especially if the invisible track query is unavailable. A failed or optional query is evidence to retain.
3. Once idle, coordinate one normal eject with the operator, store Disc 8 separately and wait for physical confirmation of Disc 5. Recheck device identity and idle state. Run the same block once with disc=5. Leave Disc 5 loaded. Never force a tray operation.

```bash
(
  disc=8
  out=$(mktemp -d "/var/tmp/mars-status-d${disc}.XXXXXXXX") || exit 1
  echo "$out"
  rc=0
  python3 mars-packet/bench.py survey /dev/sr0 >"$out/survey.log" 2>&1 || rc=$?
  cat "$out/survey.log"
  echo "survey exit $rc"
  if [ "$rc" = 0 ] && command -v xorriso >/dev/null; then
    xorriso -no_rc -indev /dev/sr0 -toc -end >"$out/toc.log" 2>&1 || rc=$?
    cat "$out/toc.log"
    echo "toc exit $rc"
  fi
)
```

For each sleeve report CD-R profile (9), erasable flag, disc_state, track number, damage flag, NWA validity, NWA only if valid, free sectors, TOC status, errors and log location. Inspect optional query messages even on survey exit 0.

- State 0, nonerasable CD-R, undamaged track, valid NWA 0 and positive space mean a blank candidate. The original free count was 359,844.
- State 1 is incomplete. Report an append candidate only with a valid undamaged writable track and positive space. Note any TOC evidence of appendability separately. Do not assume a fresh SAO burn is possible.
- State 2 is complete. An unavailable invisible track is expected on closed media.
- For missing, conflicting or ambiguous evidence report unknown and preserve diagnostics. A blank report cannot predict successful laser calibration.

No extra media, test writes, burns, calibration commands, formatting, closure, reset or retries. Append a two-row comparison here, return ownership to Cloud and push only HANDOFF.md to main. Report the commit ID.

### 2026-12-27 — Disc 8 only, first daily checkpoint

Supersedes the two-disc inventory. Do not touch Disc 5. Preserve the Disc 8 survey and report its readings. Only proceed to recording when the operator directly relays the one-session instruction. No automatic execution from this file.

Prepare this synthetic first-day image from the repository root on Gangleri. It contains 50 messages including ACKs and 24 hourly summaries. Cloud recovered and compared all 74 rows from the image. The trailing zero padding brings the image to 300 sectors for the first track.

```bash
set -e
out=$(mktemp -d /tmp/mars-day8.XXXXXXXX)
echo "$out"
mkdir "$out/source"
python3 - "$out" <<'PY'
import journal as j, sys
from pathlib import Path
out = Path(sys.argv[1])
events = [(i*1728, "ACK" if i%2 else "RX") for i in range(50)]
events += [(h*3600, "TEL") for h in range(24)]
rows = []
for seq, (t, tag) in enumerate(sorted(events), 1):
    stamp = f"2026-01-01T{t//3600:02}:{t//60%60:02}:{t%60:02}Z"
    rows.append(j.fields(seq, stamp, f"{tag} SYNTHETIC D8 {seq:03} {stamp}".encode()))
blob = j.build("8"*32, 1, 1, 1, j.ZERO, b"".join(rows))
(out/"source"/j.filename(1)).write_bytes(blob)
(out/"tip").write_text(j.sha(blob)+"\n")
(out/"expected").write_bytes(b"".join(row[34:114]+b"\n" for row in rows))
PY
xorriso -no_rc -as mkisofs -V MARSCDR1 -o "$out/day.iso" "$out/source"
test "$(stat -c %s "$out/day.iso")" -le 614400
truncate -s 614400 "$out/day.iso"
python3 mars.py recover "$out/day.iso" --tip "$(cat "$out/tip")" >"$out/model"
cmp "$out/expected" "$out/model"
sha256sum "$out/day.iso" >"$out/image.sha256"
```

Confirm that the batch digest is `307c8edb291183ceb8372b4a9a3cd5f94b11521c0ae14fe83f54eab8b2d875a0`. Keep the same working directory and out variable. Verify operator identification of Disc 8, idle GU90N A1C3 at /dev/sr0, stable power and no competing software. Require the current Disc 8 survey to show blank nonerasable CD-R, valid NWA 0, undamaged track and 359,844 free sectors. Use existing results if continuously loaded. If missing, use the read-only survey above on Disc 8 only. Stop if a prior daily attempt may have started, media changed or anything disagrees.

For one directly authorized attempt, record one conventional TAO session, leaving the disc appendable. Do not repeat any step on error.

```bash
set -e
sha256sum -c "$out/image.sha256"
mkdir "$out/attempt"
rc=0
xorriso -no_rc -as cdrecord -v dev=/dev/sr0 speed=10 -tao -multi -data "$out/day.iso" >"$out/attempt/burn.log" 2>&1 || rc=$?
echo "$rc" >"$out/attempt/status"
cat "$out/attempt/burn.log"
test "$rc" -eq 0
```

Only on successful session completion, inspect the TOC with `xorriso -no_rc -indev /dev/sr0 -toc -end`. Require one readable session starting at LBA 0 and appendable media. Verify in place without ejecting.

```bash
set -e
python3 mars.py recover /dev/sr0 --tip "$(cat "$out/tip")" >"$out/recovered" 2>"$out/recovery.log"
cmp "$out/expected" "$out/recovered"
```

Stop on any error. No second session, packet trial, retry, reset, disc finalization or ejection. Preserve logs on Munin. Report preflight, status, sense, TOC, free space, recovery count and comparison or skipped steps. Return ownership to Cloud. A second append and reload recovery remain separate tests.

### 2026-12-27 — Munin Disc 8 daily checkpoint under efba038

- Disc 5 inspection and swap canceled. Disc 8 remained loaded after operator identification and survey (sequence 35). Idle GU90N A1C3 at /dev/sr0, mains power, no prior daily attempt. Preflight survey and TOC both exited 0 without errors. Profile 9, nonerasable, state 0 blank, track 1 undamaged, valid NWA 0, 359,844 writable sectors, zero sessions. These are pre-attempt values only.
- Source image recovered and compared exactly, 25 RX, 25 ACK and 24 hourly TEL rows. Batch digest `307c8edb291183ceb8372b4a9a3cd5f94b11521c0ae14fe83f54eab8b2d875a0`. Padded 300-sector ISO SHA-256 `701556555c1e09ddba7221ce87059aa97a5896323dc2a088e7e9f73ca0612e85`.
- One xorriso 1.5.6 TAO -multi invocation at requested 10×, actual speed unknown. 14:32:40.314–14:34:15.323 UTC, 95.010 seconds. Recorder exit 5, block exit 1. Initial write(0,16) failed with 03/73/03 power calibration area error. Within that invocation libburn announced 300 sectors of minimum-track padding, logged the same LBA 0 calibration failure again and 18 invalid-address errors (05/21/02) at LBAs 16 through 288 in steps of 16.
- Stopped at recorder exit. No relaunch, second session, disc finalization request or ejection. Session completion unconfirmed. Post-write TOC and recovery skipped. Appendability, remaining space and NWA unknown. Zero records verified on disc. Keep the checkpoint unacknowledged.
- Munin archive `/var/tmp/munin-day8.UOFItdtq/` contains copies of Gangleri `/var/tmp/mars-status-d8.TmsJbgkt/` and `/tmp/mars-day8.YRUJJkM8/` including full recorder log, image and source. Cloud should review libburn padding after calibration failure before planning any further tests. Blank status did not predict calibration success.

### Disc 5 only — repeat the Disc 8 daily checkpoint

This supersedes the Disc 5 cancellation. Act only on the operator's direct relay for this test. Disc 5 previously failed SAO calibration. Its current state is unknown. Do not run any earlier burn block.

1. On Gangleri confirm stable mains power and an idle, unmounted GU90N A1C3 at /dev/sr0 with no competing access. Coordinate a normal swap with the operator if needed. Set Disc 8 aside. Wait for physical confirmation of Disc 5. Stop for uncertain identity, a previous Disc 5 daily attempt or any subsequent media change.
2. From the repository root use a fresh Disc 5 work directory. Copy only day.iso and expected from the preserved Disc 8 run on Gangleri or its Munin archive above. Keep the D8 synthetic labels for identical input. Set src to the directory containing those files. Run each block in Bash and check its result before continuing.

```bash
set -e
out=$(mktemp -d /var/tmp/mars-day5.XXXXXXXX)
echo "$out"
cp "${src:?}/day.iso" "$src/expected" "$out/"
tip=307c8edb291183ceb8372b4a9a3cd5f94b11521c0ae14fe83f54eab8b2d875a0
printf '%s  %s\n' 701556555c1e09ddba7221ce87059aa97a5896323dc2a088e7e9f73ca0612e85 "$out/day.iso" >"$out/image.sha256"
sha256sum -c "$out/image.sha256"
python3 mars.py recover "$out/day.iso" --tip "$tip" >"$out/model"
cmp "$out/expected" "$out/model"
test "$(wc -l <"$out/model")" -eq 74
python3 mars-packet/bench.py survey /dev/sr0 >"$out/survey.log" 2>&1
xorriso -no_rc -indev /dev/sr0 -toc -end >"$out/pre-toc.log" 2>&1
cat "$out/survey.log" "$out/pre-toc.log"
```

3. Inspect both logs. Require error-free blank nonerasable CD-R profile 9, state 0, zero sessions, undamaged track 1, valid NWA 0 and 359,844 free sectors. Stop on any disagreement. Reconfirm exclusive access. One recorder invocation is authorized. As seen on Disc 8, libburn may issue further padding writes internally after calibration fails. Preserve the first error and the entire log. Never relaunch or manually pad.

```bash
set -e
sha256sum -c "$out/image.sha256"
mkdir "$out/attempt"
rc=0
xorriso -no_rc -as cdrecord -v dev=/dev/sr0 speed=10 -tao -multi -data "$out/day.iso" >"$out/attempt/burn.log" 2>&1 || rc=$?
echo "$rc" >"$out/attempt/status"
cat "$out/attempt/burn.log"
test "$rc" -eq 0
```

4. Only after clean recorder exit and confirmed session completion, save the output of `xorriso -no_rc -indev /dev/sr0 -toc -end`. Require one readable session at LBA 0 and appendable status. Then verify in place.

```bash
set -e
python3 mars.py recover /dev/sr0 --tip "$tip" >"$out/recovered" 2>"$out/recovery.log"
cmp "$out/expected" "$out/recovered"
```

Stop on any failure or uncertainty and leave the checkpoint unacknowledged. Leave Disc 5 loaded. No retries, reset, finalization, second session or other media tests. Archive logs on Munin. Report preflight, image hash, speed, elapsed time, exit status, first sense and LBA, padding behavior, post-write TOC, remaining space, recovery count, comparison and skipped steps. Return ownership to Cloud, commit and push only HANDOFF.md to main and report the commit ID.

### 2026-12-27 — Munin Disc 5 checkpoint under 4185980

- Operator stored Disc 8 and confirmed original Disc 5, stable power, normal operation and no previous daily attempt. Idle unmounted GU90N A1C3 at /dev/sr0, media sequence 37 through recording start. Fresh survey and TOC passed. Blank nonerasable CD-R profile 9, state 0, zero sessions, track 1 undamaged, valid NWA 0, 359,844 free sectors. An added display filter after the completed preflight block caused a shell syntax error (exit 2). Reviewed the saved successful results without repeating any drive query.
- Copied the Disc 8 ISO and expected rows unchanged. SHA-256 `701556555c1e09ddba7221ce87059aa97a5896323dc2a088e7e9f73ca0612e85`. Source recovery verified the required tip and matched all 74 rows exactly.
- One xorriso 1.5.6 TAO -multi invocation, requested 10×, actual speed unknown. 14:40:30.585–14:41:46.311 UTC, 75.725 s. Recorder exit 5, recording block exit 1. First write(0,16) failed at LBA 0 with 03/73/03 power calibration area error. Within that invocation libburn announced 300 sectors of minimum-track padding, logged another 03/73/03 at LBA 0 and 18 invalid-address errors (05/21/02) at LBAs 16–288 in steps of 16.
- Stopped at recorder exit. No relaunch, manual padding, second session, finalization, reset or ejection. Disc 5 remains loaded. Session completion unconfirmed. Post-write TOC, recovery and on-disc comparison skipped. Appendability and remaining space unknown, zero records verified on disc. Keep checkpoint unacknowledged.
- Evidence on Gangleri in `/var/tmp/mars-day5.vjaC3YZ2/` and mirrored on Munin in `/var/tmp/munin-day5.tAPvrbbm/`. Both previously failed SAO discs reproduced the same TAO calibration and padding errors. Cloud should treat appendability as untested and account for prior calibration failures when assessing these results.
