# Munin handoff for reconstructing mARScom-log

**Munin agent, restore the four phases locally and report results before committing or pushing any implementation.** This document is the recovery copy. The original Cloud checkout became inaccessible after the tests. Its condition is unknown. Preserve any newer or local work. Keep the separate hardware instructions in [HANDOFF.md](HANDOFF.md) intact. This task authorizes synthetic databases and file-backed images only. Do not access the appliance, Gangleri, physical drives or printers, deploy system units, enable a timer or send real alerts.

## What survived

The [roadmap](ROADMAP.md) defines weekly independent full SQLite backups and offline recovery. Use the exact capitalization mARScom. The prior implementation was local on main at abbreviated base 08e7fb9.

- Both executable scripts below are transcribed from complete source listings in the conversation. Their lengths agree with the original file listings (9,231 bytes and 205 lines for backup, 4,528 bytes and 120 lines for restore). No original source hashes were available to establish byte identity.
- The configuration, service, timer and operator guide are transcribed from complete outputs. The guide contains deployment instructions for later use only.
- The original Python files were only partially visible. The optical tests for foreign media, multisession WAL, aggregate and weekly rotation use recovered method bodies. Their harness, five other optical tests and all eight SQLite tests are reconstructions. Review them before running. The old suite reported 55 tests passing in 68.712 seconds with the large workload enabled, including existing repository tests. That result predates this transcription. These replacements have not been run.
- The exact local README change is missing. Replace only the stale opening reference to the five-path daily plan with links to ROADMAP.md and OPERATOR.md and identify the remainder as legacy prototype material. Preserve prior work and tests. Raspberry Pi replication, printer integration and Last Will are out of scope.

## Recover without overwriting files

From the checkout containing this handoff, inspect `git status --short`. Run the following with Python 3 to extract all eight files into a newly created sibling directory outside the checkout. Compare before copying into your local working tree. The extractor never runs the recovered scripts.

```sh
python3 - <<'PY'
from pathlib import Path
import re, tempfile
root = Path.cwd()
doc = (root / "MUNIN-RECONSTRUCTION.md").read_text(encoding="utf-8")
expected = {"mARScom-backup", "mARScom-restore", "mARScom-log.conf",
            "mARScom-backup.service", "mARScom-backup.timer", "OPERATOR.md",
            "test_sqlite_backup.py", "test_optical_backup.py"}
parts = re.findall(r"^### FILE ([\w.-]+)\n\n~~~~\w+\n(.*?)^~~~~$", doc, re.M | re.S)
if len(parts) != len(expected) or {k for k, _ in parts} != expected:
    raise SystemExit("Unexpected handoff structure")
sizes = {"mARScom-backup": 9231, "mARScom-restore": 4528}
out = Path(tempfile.mkdtemp(prefix="mARScom-recovery-", dir=root.parent))
print(out)
for name, source in parts:
    data = source.encode("utf-8")
    if name in sizes and len(data) != sizes[name]:
        raise SystemExit("Check script length for " + name)
    path = out / name
    with path.open("xb") as f:
        f.write(data)
    path.chmod(0o700 if name in sizes else 0o600)
    print(name, len(data), "bytes")
PY
```

## Verify in order

Use Linux with Python 3, Bash, sqlite3, zstd, xorriso, coreutils, diffutils and util-linux. Work in the extracted directory first. Confirm that both scripts are executable. Use a temporary filesystem with sufficient free space for several copies of the aggregate database.

```sh
bash -n mARScom-backup
bash -n mARScom-restore
python3 -m unittest -v test_sqlite_backup
MARSCOM_LARGE_TEST=1 python3 -m unittest -v test_optical_backup
systemd-analyze calendar --iterations=2 'Sun *-*-* 02:00:00 UTC'
systemd-analyze verify ./mARScom-backup.service ./mARScom-backup.timer
```

1. **Snapshot and restore.** Confirm committed WAL rows appear in a standalone snapshot, uncommitted edits stay out, and recovery works after removing the synthetic source. Check existing targets, invalid input and sidecars.
2. **Compression and integrity.** Verify compressed and uncompressed SHA-256 checks, archive damage, invalid manifests and a broken SQLite index even with matching hashes. Keep the raw snapshot interface.
3. **Multisession recording.** Confirm previous backups survive later appends, verify full readback, reject foreign images and duplicate IDs, and exercise both profiles. General traffic is 50 messages or acknowledgements at 80 bytes each and 24 hourly summaries at 128 bytes each per day. Run 52 weeks across two 26-session images. Aggregate uses 838,048 message rows at 328 bytes and 8,736 summaries at 128 bytes, totaling 846,784 rows. The zero-filled aggregate payloads exercise volume and correctness. They cannot predict compression ratios or annual disc use.
4. **Scheduling.** Check the disabled configuration and both profiles, lock contention, invalid settings, mixed compression, media warnings, exit 75, simulated wall notifications and rotation. Inspect the systemd EnvironmentFile against the test environment. Direct scheduled execution and static unit validation leave live activation and actual alert delivery unverified.

After merging locally, inspect the existing tests for hardware dependencies before running `MARSCOM_LARGE_TEST=1 python3 -m unittest discover -v`. Report actual counts, skips, failures, versions and differences. Keep a separate local archive of the reconstructed files with a SHA-256 digest. Do not treat matching a historical test count as proof of correctness.

## Interrupted recovery experiment

See the [interrupted multisession recovery plan](INTERRUPTED-RECOVERY.md) for the test matrix, isolation requirements and acceptance criteria, and the [completed report](experiments/interrupted-recovery/REPORT.md) for results.

**Can another host retrieve week 25 by its recorded starting logical block address (LBA) after a failure halfway through week 26?** **Yes for file-backed images on the same host.** Separate-host recovery of a damaged image and physical media remain untested. The original instructions follow. The earlier JavaScript model is excluded from evidence.

- Use both synthetic workloads with the actual scheduled script in image mode. Capture each verified ID. After week 25, save the output of `xorriso -no_rc -indev "stdio:$image" -toc -end` separately. Record the session's actual sbsector in 2,048-byte sectors, ID and independently verified raw snapshot SHA-256. Preserve the clean image. Week 25 of the general fixture has 12,950 rows. Make week 26 distinguishable.
- On an expendable copy, measure a clean append for comparison. Interrupt only the test writer during its real week-26 commit at a measured midpoint. Use controlled I/O instrumentation if necessary. Document which writes reached the image. A normal completion, post hoc truncation or killing a preflight process does not establish interruption during recording. Preserve logs and the damaged copy unchanged.
- Try ordinary listing and recovery first. Then in an independent clean recovery directory use `xorriso -no_rc -load sbsector "$lba" -indev "stdio:$damaged" -ls "/mARScom/$id" -end`. Set the address **before** acquiring the drive. Use the same load options with `-osirrox on -overwrite off -extract_single` to extract the snapshot and companion checksum to fresh paths. For compressed backups keep the names snapshot.zst and snapshot.zst.sha256 together and use `./mARScom-restore snapshot.zst recovered.db`. For raw backups compare `sha256sum < snapshot.db` with snapshot.db.sha256 before invoking the raw restore. The original restore script defaults to the latest ISO tree and has no explicit LBA option.
- Require the external week-25 digest, `PRAGMA integrity_check`, row counts and expected contents to agree without using the original database or WAL. Include wrong-address and damaged-week-25 controls. Report any fallback to the current session. Test a separate host when available and clearly identify same-host runs.
- File-backed xorriso images emulate session history on overwritable storage. Physical CD-R and sequential DVD-R interruption, reload and cross-drive recovery require separate authorization. Do not assume drive firmware exposes incomplete media. Preserve failed discs without closing or repairing them.

The adversarial review also proposed station identity, database sanity checks, explicit session selection, persistent last-success status, a service timeout and printed recovery receipts. These are proposals for later review. Keep them separate from baseline reconstruction.

## Embedded files

### FILE mARScom-backup

~~~~bash
#!/bin/bash
# Native SQLite online backup. Only publish a complete, standalone snapshot.
set -euo pipefail
umask 077
unset CDPATH

fail() { echo "$*" >&2; exit 1; }
replace_media() { echo "$*" >&2; exit 75; }

notify() {
    printf 'mARScom: %s\n' "$1" >&2
    if [[ ${MARSCOM_NOTIFY:-journal} == wall ]]; then
        printf 'mARScom: %s\n' "$1" | wall -t 5 || echo "Terminal alert failed" >&2
    fi
}

# systemd loads the settings as data. Never execute a configuration file.
if [[ ${1-} == --scheduled ]]; then
    trap 'rc=$?; if (( rc == 75 )); then
        notify "Backup incomplete. Replace the medium and run the service again."
    elif (( rc != 0 )); then
        notify "Backup failed. Check journalctl -u mARScom-backup.service before retrying."
    fi' EXIT
    [[ $# == 1 ]] || fail "Unexpected scheduled arguments"
    [[ ${MARSCOM_NOTIFY-} == wall || ${MARSCOM_NOTIFY-} == journal ]] || fail "Invalid notification mode"
    [[ ${MARSCOM_MODE-} == image || ${MARSCOM_MODE-} == device ]] || fail "Select image or device mode"
    [[ ${MARSCOM_DATABASE-} == /* && ${MARSCOM_TARGET-} == /* ]] || fail "Configure absolute database and target paths"
    [[ ${MARSCOM_COMPRESSION-} == zstd || ${MARSCOM_COMPRESSION-} == none ]] || fail "Invalid compression setting"
    case ${MARSCOM_PROFILE-} in
        general) sectors=341796 ;;
        aggregate) sectors=2294921 ;;
        *) fail "Unknown station profile" ;;
    esac
    if [[ $MARSCOM_MODE == image ]]; then
        export MARSCOM_IMAGE_SECTORS=${MARSCOM_IMAGE_SECTORS:-$sectors}
    fi
    # Lock the service's private runtime directory before taking a snapshot.
    [[ -d ${RUNTIME_DIRECTORY-} ]] || fail "Missing runtime directory"
    exec 8< "$RUNTIME_DIRECTORY"
    flock -n 8 || fail "Another scheduled backup is running"
    id=$(date -u +"%Y%m%dT%H%M%S.%NZ")
    echo "Starting $MARSCOM_PROFILE backup $id ($MARSCOM_MODE, $MARSCOM_COMPRESSION)"
    "$0" "--$MARSCOM_MODE" "$MARSCOM_TARGET" "$MARSCOM_DATABASE" "$id"
    exit 0
fi

# --image is for file-backed xorriso tests. Only --device may burn media.
if [[ ${1-} == --image || ${1-} == --device ]]; then
    export LC_ALL=C
    [[ $# == 4 ]] || fail "Usage: mARScom-backup --image FILE.iso|--device /dev/srN LIVE_DATABASE ID"
    id=$4
    [[ $id =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || fail "Invalid backup ID"
    [[ -n $2 && ! -L $2 ]] || fail "Expected a direct path to the medium"
    media=$(realpath -m -- "$2")
    if [[ $1 == --image ]]; then
        [[ $media == *.iso && ( ! -e $media || -f $media ) ]] || fail "Expected a regular .iso file"
        drive=stdio:$media
    else
        [[ $media =~ ^/dev/sr[0-9]+$ && -b $media ]] || fail "Expected a Linux optical drive"
        mounts=$(lsblk -nr -o MOUNTPOINTS "$media")
        [[ -z $mounts ]] || fail "Unmount the disc before recording"
        drive=$media
    fi
    here=$(dirname -- "$(realpath -e -- "$0")")
    [[ -x $here/mARScom-restore ]] || fail "Missing mARScom-restore for readback"
    work=$(mktemp -d -- "${TMPDIR:-/tmp}/.mARScom-optical.XXXXXXXX")
    work=$(realpath -e -- "$work")
    trap 'rm -rf -- "$work"' EXIT
    trap 'exit 1' HUP INT TERM
    mkdir "$work/files"
    case ${MARSCOM_COMPRESSION-zstd} in
        zstd) file=snapshot.zst ;;
        none) file=snapshot.db ;;
        *) fail "Invalid compression setting" ;;
    esac
    "$here/mARScom-backup" "$3" "$work/files/$file" >/dev/null
    if [[ $file == snapshot.db ]]; then
        sha256sum < "$work/files/$file" > "$work/files/$file.sha256"
    fi

    # Serialize this script's writers and keep the same drive/media identity.
    if [[ $1 == --image && ! -e $media ]]; then
        (set -C; : > "$media")
    fi
    exec 9< "$media"
    flock -n 9 || fail "Medium busy"
    if [[ $1 == --device ]]; then
        sequence=/sys/class/block/${media##*/}/diskseq
        before=$(cat "$sequence")
    fi
    writer=(xorriso -no_rc -abort_on SORRY -return_with SORRY 32
            -assert_volid MARSCOM_LOG FAILURE -dev "$drive" -close off -overwrite off)
    add=(-volid MARSCOM_LOG -map "$work/files/$file" "/mARScom/$id/$file"
         -map "$work/files/$file.sha256" "/mARScom/$id/$file.sha256")
    # -rollback_end prevents xorriso's implicit commit during sizing.
    report=$("${writer[@]}" -toc -tell_media_space -find / -type d -exec echo -- \
             "${add[@]}" -print_size -rollback_end)
    if grep -Fxq "'/mARScom/$id'" <<<"$report"; then
        fail "Backup ID already exists: $id"
    fi
    if grep -q '^Media status *: is blank$' <<<"$report"; then
        [[ $1 != --image || ! -s $media ]] || fail "Refusing nonempty unrecognized image"
    elif ! grep -q '^Media status *: .*is appendable' <<<"$report"; then
        replace_media "Medium is not appendable"
    fi
    needed=$(sed -nE 's/^Image size *: *([0-9]+)s$/\1/p' <<<"$report")
    free=$(sed -nE 's/^Media space *: *([0-9]+)s$/\1/p' <<<"$report")
    [[ $needed =~ ^[1-9][0-9]*$ && $free =~ ^[0-9]+$ ]] || fail "Unknown session size or free space"
    if [[ $1 == --device ]]; then
        grep -Eq '^Media current: (CD-R|DVD-R( sequential recording)?)(,|$)' <<<"$report" ||
            fail "Expected CD-R or sequential DVD-R"
        case ${MARSCOM_PROFILE-} in
            general) grep -q '^Media current: CD-R' <<<"$report" || replace_media "General stations require CD-R" ;;
            aggregate) grep -q '^Media current: DVD-R' <<<"$report" || replace_media "Aggregate stations require DVD-R" ;;
        esac
        [[ $(cat "$sequence") == "$before" ]] || fail "Medium changed"
    elif [[ -n ${MARSCOM_IMAGE_SECTORS-} ]]; then
        # Optional upper bound in 2048-byte sectors for file-backed tests.
        limit=$MARSCOM_IMAGE_SECTORS
        [[ $limit =~ ^[1-9][0-9]{0,9}$ ]] || fail "Invalid image sector limit"
        nwa=$(sed -nE 's/^Media nwa *: *([0-9]+)s$/\1/p' <<<"$report")
        if [[ ! -s $media ]]; then nwa=0; fi
        [[ $nwa =~ ^[0-9]+$ ]] || fail "Unknown next writable sector"
        if (( limit - nwa < free )); then free=$((limit - nwa)); fi
    fi
    (( needed <= free )) || replace_media "Insufficient capacity: need $needed sectors, have $free"
    echo "Session requires $needed sectors of 2048 bytes, $free available" >&2
    "${writer[@]}" "${add[@]}" -commit -end >&2

    # Reopen with a separate reader. Compare the restored bytes against the
    # original local digest, independently of the checksums read from media.
    "$here/mARScom-restore" "$1" "$media" "$id" "$work/verified.db" >/dev/null
    expected=$(awk '$2 == "snapshot" || $2 == "-" {print $1}' "$work/files/$file.sha256")
    actual=$(sha256sum < "$work/verified.db")
    [[ ${actual%% *} == "$expected" ]] || fail "Readback differs from source snapshot"
    # An early warning only. The next run always measures the actual fit.
    if (( free - needed < needed )); then
        notify "Backup verified. Prepare replacement media before the next backup."
    fi
    printf 'Recorded and verified %s on %s\n' "$id" "$media"
    exit 0
fi

if [[ $# != 2 || -z $2 ]]; then
    echo "Usage: mARScom-backup LIVE_DATABASE NEW_SNAPSHOT[.zst]" >&2
    echo "       mARScom-backup --scheduled (uses service environment)" >&2
    echo "       mARScom-backup --image FILE.iso|--device /dev/srN LIVE_DATABASE ID" >&2
    exit 2
fi
source_db=$(realpath -e -- "$1")
if [[ ! -f $source_db || ! -s $source_db ]]; then
    echo "Expected a nonempty SQLite database: $1" >&2
    exit 1
fi
case "$2" in
    *-wal|*-shm|*-journal)
        echo "Refusing a SQLite sidecar name as output: $2" >&2
        exit 1 ;;
esac
for suffix in '' -wal -shm -journal; do
    if [[ -e $2$suffix || -L $2$suffix ]]; then
        echo "Refusing to overwrite existing path: $2$suffix" >&2
        exit 1
    fi
done

# A .zst destination requests compression. Keep the companion manifest
# beside it. Other filenames retain the Phase 1 native SQLite format.
if [[ $2 == *.zst && ( -e $2.sha256 || -L $2.sha256 ) ]]; then
    echo "Refusing to overwrite existing checksum: $2.sha256" >&2
    exit 1
fi

work=$(mktemp -d -- "$(dirname -- "$2")/.mARScom-backup.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' HUP INT TERM
# Keep user paths out of the SQLite shell's dot-command parser.
(
    cd -- "$work"
    sqlite3 -batch -bail -init /dev/null -readonly "$source_db" \
        '.timeout 5000' '.backup snapshot'
    [[ -s snapshot ]]
    result=$(sqlite3 -batch -bail -init /dev/null -readonly snapshot 'PRAGMA integrity_check;')
    if [[ $result != ok ]]; then
        printf 'SQLite integrity_check failed: %s\n' "$result" >&2
        exit 1
    fi
    if [[ $2 == *.zst ]]; then
        zstd -q -c snapshot > snapshot.zst
        zstd -q -dc snapshot.zst | cmp - snapshot
        sha256sum snapshot.zst snapshot > checksums
    fi
)
# Publish the manifest first so an interrupted backup cannot present a
# compressed snapshot without its checksums. Never replace an existing path.
if [[ $2 == *.zst ]]; then
    ln -T -- "$work/checksums" "$2.sha256"
    if ! ln -T -- "$work/snapshot.zst" "$2"; then
        [[ $work/checksums -ef $2.sha256 ]] && rm -- "$2.sha256"
        exit 1
    fi
else
    ln -T -- "$work/snapshot" "$2"
fi
printf 'Saved snapshot to %s\n' "$2"
~~~~

### FILE mARScom-restore

~~~~bash
#!/bin/bash
# Restore a standalone snapshot without opening the original station database.
set -euo pipefail
umask 077
unset CDPATH

if [[ ${1-} == --image || ${1-} == --device ]]; then
    export LC_ALL=C
    fail() { echo "$*" >&2; exit 1; }
    [[ $# == 4 || ( $# == 3 && ${3-} == --list ) ]] ||
        fail "Usage: mARScom-restore --image FILE.iso|--device /dev/srN {--list|ID NEW_DATABASE}"
    media=$(realpath -e -- "$2")
    if [[ $1 == --image ]]; then
        [[ -f $media && -s $media ]] || fail "Expected a recorded ISO file"
        drive=stdio:$media
    else
        [[ $media =~ ^/dev/sr[0-9]+$ && -b $media ]] || fail "Expected a Linux optical drive"
        drive=$media
    fi
    reader=(xorriso -no_rc -abort_on SORRY -return_with SORRY 32
            -assert_volid MARSCOM_LOG FAILURE -indev "$drive")
    if [[ $3 == --list && $# == 3 ]]; then
        # Each new session imports the previous ISO directory tree.
        "${reader[@]}" -find /mARScom -type f -exec echo -- -end |
            sed -nE "s#^'/mARScom/([A-Za-z0-9][A-Za-z0-9._-]{0,63})/snapshot\\.(zst|db)'\$#\\1#p" |
            sort
        exit 0
    fi
    [[ $3 =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || fail "Invalid backup ID"
    work=$(mktemp -d -- "${TMPDIR:-/tmp}/.mARScom-optical.XXXXXXXX")
    work=$(realpath -e -- "$work")
    trap 'rm -rf -- "$work"' EXIT
    trap 'exit 1' HUP INT TERM
    # Select exactly one regular snapshot without extracting arbitrary paths.
    base=/mARScom/$3
    entries=$("${reader[@]}" -find "$base" -type f -exec echo -- -end)
    file=
    for candidate in snapshot.zst snapshot.db; do
        if grep -Fxq "'$base/$candidate'" <<<"$entries"; then
            [[ -z $file ]] || fail "Ambiguous backup ID"
            file=$candidate
        fi
    done
    [[ -n $file ]] || fail "Missing snapshot"
    "${reader[@]}" -osirrox on -overwrite off \
        -extract_single "$base/$file" "$work/$file" \
        -extract_single "$base/$file.sha256" "$work/$file.sha256" -end >&2
    for item in "$work/$file" "$work/$file.sha256"; do
        [[ -f $item && ! -L $item ]] || fail "Expected regular snapshot files"
    done
    if [[ $file == snapshot.db ]]; then
        sha256sum < "$work/$file" | cmp -s - "$work/$file.sha256" ||
            fail "Snapshot checksum mismatch"
    fi
    "$0" "$work/$file" "$4"
    exit 0
fi

if [[ $# != 2 || -z $2 ]]; then
    echo "Usage: mARScom-restore SNAPSHOT[.zst] NEW_DATABASE" >&2
    echo "       mARScom-restore --image FILE.iso|--device /dev/srN {--list|ID NEW_DATABASE}" >&2
    exit 2
fi
snapshot=$(realpath -e -- "$1")
if [[ ! -f $snapshot || ! -s $snapshot ]]; then
    echo "Expected a nonempty SQLite snapshot: $1" >&2
    exit 1
fi
if [[ -s $snapshot-wal || -s $snapshot-journal ]]; then
    echo "Snapshot has a transaction sidecar. Select a standalone backup." >&2
    exit 1
fi
case "$2" in
    *-wal|*-shm|*-journal)
        echo "Refusing a SQLite sidecar name as output: $2" >&2
        exit 1 ;;
esac
for suffix in '' -wal -shm -journal; do
    if [[ -e $2$suffix || -L $2$suffix ]]; then
        echo "Refusing to overwrite existing path: $2$suffix" >&2
        exit 1
    fi
done

work=$(mktemp -d -- "$(dirname -- "$2")/.mARScom-restore.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' HUP INT TERM
# Stage on writable storage, including when the archive is read-only.
(
    cd -- "$work"
    if [[ $snapshot == *.zst ]]; then
        if [[ ! -f $snapshot.sha256 || ! -s $snapshot.sha256 ]]; then
            echo "Missing checksum file: $snapshot.sha256" >&2
            exit 1
        fi
        # Compare generated lines directly. Never follow paths from a manifest.
        cat -- "$snapshot" > snapshot.zst
        sha256sum snapshot.zst > actual
        if ! head -n 1 -- "$snapshot.sha256" | cmp -s - actual; then
            echo "Compressed snapshot checksum mismatch" >&2
            exit 1
        fi
        zstd -q -dc snapshot.zst > snapshot
        sha256sum snapshot >> actual
        if ! cmp -s -- actual "$snapshot.sha256"; then
            echo "Uncompressed snapshot checksum mismatch or invalid manifest" >&2
            exit 1
        fi
    else
        cat -- "$snapshot" > snapshot
    fi
    [[ -s snapshot ]]
    result=$(sqlite3 -batch -bail -init /dev/null -readonly snapshot 'PRAGMA integrity_check;')
    if [[ $result != ok ]]; then
        printf 'SQLite integrity_check failed: %s\n' "$result" >&2
        exit 1
    fi
)
ln -T -- "$work/snapshot" "$2"
printf 'Restored database to %s\n' "$2"
~~~~

### FILE mARScom-log.conf

~~~~ini
# systemd EnvironmentFile for mARScom-backup.service.
# Set both absolute paths and select image or device before starting the service.
MARSCOM_DATABASE=
MARSCOM_TARGET=
MARSCOM_MODE=disabled

# general uses CD-R, aggregate uses sequential DVD-R.
MARSCOM_PROFILE=general
# zstd or none. Both retain SHA-256 and SQLite verification.
MARSCOM_COMPRESSION=zstd
# wall sends a local terminal alert. journal only logs the message.
MARSCOM_NOTIFY=wall
~~~~

### FILE mARScom-backup.service

~~~~ini
[Unit]
Description=mARScom verified SQLite backup
After=local-fs.target

[Service]
Type=oneshot
User=marscom-log
SupplementaryGroups=cdrom
EnvironmentFile=/etc/mARScom-log.conf
RuntimeDirectory=mARScom-log
RuntimeDirectoryMode=0700
UMask=0077
ExecStart=/bin/bash /usr/local/bin/mARScom-backup --scheduled
StandardOutput=journal
StandardError=journal
SyslogIdentifier=mARScom-backup
Restart=no
~~~~

### FILE mARScom-backup.timer

~~~~ini
[Unit]
Description=Weekly mARScom SQLite backup

[Timer]
OnCalendar=Sun *-*-* 02:00:00 UTC
Persistent=true
Unit=mARScom-backup.service

[Install]
WantedBy=timers.target
~~~~

### FILE OPERATOR.md

~~~~markdown
# mARScom-log installation and recovery

Each run captures a full SQLite snapshot. It appends a new session, reopens the medium and restores the snapshot to temporary storage. Success requires matching SHA-256 digests and a passing SQLite integrity check. Earlier snapshots remain individually selectable. Keep the scripts and the Linux tools available on a separate recovery host.

**Qualification status.** File-backed ISO tests exercise the software. Physical multisession CD-R and DVD-R recording, reload and independent-reader recovery still need testing on the intended hardware. Use a dedicated drive and disposable test media before relying on scheduled burns.

## Install on Linux with systemd

From the checkout, on Debian or Ubuntu, install the dependencies and create the service account once. Use an existing service account instead if needed by overriding `User=` in a service drop-in. The unit adds the `cdrom` group. Check the local drive permissions.

```sh
sudo apt install sqlite3 zstd xorriso coreutils diffutils util-linux bsdutils
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin marscom-log
sudo install -m 0755 mARScom-backup mARScom-restore /usr/local/bin/
sudo install -m 0644 mARScom-backup.service mARScom-backup.timer /etc/systemd/system/
sudo install -o root -g root -m 0600 mARScom-log.conf /etc/mARScom-log.conf
sudo systemctl daemon-reload
```

Preserve the local configuration on upgrades. The service account needs directory traversal and read access to the database and any live WAL and shared-memory files. SQLite may need to create sidecars if they are absent. Test with the intended privileges. Keep enough local temporary space for the full database and several compressed or uncompressed copies. Set `TMPDIR` in the environment file to use a private writable directory on a larger filesystem.

## Configure and test without a burner

The template is disabled and has no default target. Edit `/etc/mARScom-log.conf` with `sudoedit`. Use absolute paths and quote paths containing spaces. The service reads this file as a systemd environment file at each start. For an initial test, set the database path to a synthetic SQLite database and choose a writable ISO destination.

```ini
MARSCOM_DATABASE=/path/to/test.db
MARSCOM_MODE=image
MARSCOM_TARGET=/var/lib/mARScom-log/trial.iso
MARSCOM_PROFILE=general
MARSCOM_COMPRESSION=zstd
MARSCOM_NOTIFY=wall
```

```sh
sudo install -d -m 0700 -o marscom-log -g marscom-log /var/lib/mARScom-log
sudo systemctl start mARScom-backup.service
sudo journalctl -u mARScom-backup.service -n 40 --no-pager
sudo -u marscom-log /usr/local/bin/mARScom-restore --image /var/lib/mARScom-log/trial.iso --list
```

| Setting | Choices |
|---|---|
| Profile | `general` for CD-R or `aggregate` for sequential DVD-R. Image tests use nominal 700 MB or 4.7 GB limits. Physical runs query actual capacity. |
| Compression | `zstd` by default or `none`. The restore script detects the format on the medium. Both modes store checksums. |
| Notifications | `wall` writes a journal message and attempts to alert logged-in terminals. `journal` logs only. Monitor service failures separately on unattended hosts. |

## Schedule and rotate media

**Device mode writes permanently.** Set the actual database path, `MARSCOM_MODE=device` and `MARSCOM_TARGET=/dev/sr0` only after identifying the correct Linux drive. Reserve it for mARScom-log, disable automount for it, and load an unmounted blank disc of the selected type or an appendable `MARSCOM_LOG` disc. Do not swap media during a run. The volume label is shared across stations, so label and segregate physical discs by station.

After testing a manual service run, enable the timer on the deployment host.

```sh
sudo systemctl enable --now mARScom-backup.timer
systemctl list-timers mARScom-backup.timer
```

The default is Sunday at 02:00 UTC. A persistent timer can start one catch-up backup immediately after downtime. A failed run needs operator attention. To change the schedule, use `sudo systemctl edit mARScom-backup.timer`. Clear the previous calendar first. For example, to run Wednesdays at 03:00 UTC, enter the following drop-in.

```ini
[Timer]
OnCalendar=
OnCalendar=Wed *-*-* 03:00:00 UTC
```

Restart the timer with `sudo systemctl restart mARScom-backup.timer` and check the next run. Stop future runs with `sudo systemctl disable --now mARScom-backup.timer`. Let an active writer finish before removing a disc.

- Look for **Recorded and verified** and the UTC backup ID. A low-space warning estimates the next session using the current session size. Media overhead and database growth can change that estimate.
- If space is insufficient or the medium cannot accept another session, check the journal, store the old disc offline, load a fresh disc and start the service manually. Check that the new backup verifies.
- If writing or readback fails, preserve the disc and logs. A visible ID alone does not establish success. Test retrieval before deciding whether to retry on fresh media. No automatic erase, ejection, finalization or immediate retry occurs.
- Protect the media physically. Compression and checksums provide no confidentiality or proof of authorship.

## Recover offline

Use a clean Linux host with the dependencies and `mARScom-restore`. No timer, primary database or network connection is required. List backups, select an ID and choose a **new** output path on a writable local filesystem supporting hard links.

```sh
mARScom-restore --device /dev/sr0 --list
mARScom-restore --device /dev/sr0 BACKUP_ID ./recovered.db
sqlite3 -readonly ./recovered.db 'PRAGMA integrity_check;'
```

For an ISO file, substitute `--image /path/to/trial.iso` for `--device /dev/sr0`. If verification fails, try an earlier backup or another disc. Check the recovered contents before putting them into use. The scripts never replace the live database.
~~~~

### FILE test_sqlite_backup.py

~~~~python
"""Replacement tests reconstructed from the eight original test names and behavior."""
from contextlib import closing
from pathlib import Path
import hashlib
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent

class SQLiteBackup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="mARScom test ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.db = self.folder / "live 'station'.db"
        self.raw = self.folder / "backup.db"
        self.z = self.folder / "backup.zst"
        self.manifest = Path(str(self.z) + ".sha256")
        self.out = self.folder / "new.db"
        with closing(sqlite3.connect(self.db)) as c:
            c.executescript("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT);"
                            "CREATE INDEX idx ON t(v); INSERT INTO t(v) VALUES('first');"
                            "PRAGMA user_version=14;")

    def call(self, action, src, dest, ok=True):
        r = subprocess.run([ROOT / ("mARScom-" + action), src, dest],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stderr)

    def test_live_wal_and_independent_recovery(self):
        with closing(sqlite3.connect(self.db)) as c:
            c.executescript("PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=0;"
                            "PRAGMA wal_checkpoint(TRUNCATE); INSERT INTO t(v) VALUES('second');")
            c.execute("DELETE FROM t")
            for target in (self.raw, self.z):
                self.call("backup", self.db, target)
            c.rollback()
        self.db.unlink()
        for src in (self.raw, self.z):
            self.call("restore", src, self.out)
            with closing(sqlite3.connect(self.out)) as c:
                self.assertEqual(c.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
                self.assertEqual(c.execute("PRAGMA user_version").fetchone(), (14,))
                self.assertEqual(c.execute("SELECT v FROM t ORDER BY id").fetchall(),
                                 [("first",), ("second",)])
            self.out.unlink()

    def test_existing_targets_and_sidecars(self):
        self.call("backup", self.db, self.raw)
        for action, src in (("backup", self.db), ("restore", self.raw)):
            for suffix in ("", "-wal", "-shm", "-journal"):
                guard = Path(str(self.out) + suffix)
                guard.write_bytes(b"keep")
                self.call(action, src, self.out, False)
                self.assertEqual(guard.read_bytes(), b"keep")
                guard.unlink()
                self.assertFalse(self.out.exists())
                if suffix:
                    self.call(action, src, guard, False)
                    self.assertFalse(guard.exists())

    def test_invalid_inputs_leave_no_output(self):
        bad = self.folder / "invalid.db"
        for value in (None, b"", b"invalid"):
            if value is not None:
                bad.write_bytes(value)
            for action in ("backup", "restore"):
                self.call(action, bad, self.out, False)
                self.assertFalse(self.out.exists())

    def test_restore_refuses_live_wal(self):
        with closing(sqlite3.connect(self.db)) as c:
            c.executescript("PRAGMA journal_mode=WAL; INSERT INTO t(v) VALUES('pending');")
            self.call("restore", self.db, self.out, False)
            self.assertFalse(self.out.exists())

    def test_archive_and_manifest_damage(self):
        self.call("backup", self.db, self.z)
        data, hashes = self.z.read_bytes(), self.manifest.read_bytes()
        for archive, manifest in ((data[:-1], hashes), (data, None), (data, hashes[:20]),
                                  (data, hashes + b"extra\n"), (data, hashes[:-4] + b"bad\n")):
            self.z.write_bytes(archive)
            if manifest is None:
                self.manifest.unlink()
            else:
                self.manifest.write_bytes(manifest)
            self.call("restore", self.z, self.out, False)
            self.assertFalse(self.out.exists())

    def test_checksum_collision(self):
        self.manifest.write_bytes(b"keep")
        self.call("backup", self.db, self.z, False)
        self.assertFalse(self.z.exists())
        self.assertEqual(self.manifest.read_bytes(), b"keep")

    def test_invalid_index_even_with_matching_checksums(self):
        with closing(sqlite3.connect(self.db)) as c:
            page = c.execute("SELECT rootpage FROM sqlite_master WHERE name='idx'").fetchone()[0]
            size = c.execute("PRAGMA page_size").fetchone()[0]
        bad = bytearray(self.db.read_bytes())
        bad[(page-1)*size] = 0
        compressed = subprocess.run(["zstd", "-q", "-c"], input=bytes(bad),
                                    capture_output=True, check=True).stdout
        self.z.write_bytes(compressed)
        self.manifest.write_text(hashlib.sha256(compressed).hexdigest() + "  snapshot.zst\n" +
                                 hashlib.sha256(bad).hexdigest() + "  snapshot\n")
        self.call("restore", self.z, self.out, False)
        self.assertFalse(self.out.exists())
~~~~

### FILE test_optical_backup.py

~~~~python
"""Reconstructed harness with four recovered optical tests. See MUNIN-RECONSTRUCTION.md."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

class OpticalBackup(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder = Path(t.name).resolve()
        self.db = self.folder / "source.db"
        self.media = self.folder / "trial.iso"
        self.output = self.folder / "restored.db"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("MARSCOM_")}
        self.env.update(LC_ALL="C", TMPDIR=str(self.folder))

    def create_station(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("CREATE TABLE t(id INTEGER PRIMARY KEY); INSERT INTO t VALUES(1);")

    def call(self, action, *args, success=True):
        result = subprocess.run([ROOT / ("mARScom-" + action), "--image", self.media, *args],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def scheduled(self, **overrides):
        env = dict(self.env, RUNTIME_DIRECTORY=str(self.folder), MARSCOM_PROFILE="general",
                   MARSCOM_COMPRESSION="zstd", MARSCOM_DATABASE=str(self.db),
                   MARSCOM_TARGET=str(self.media), MARSCOM_NOTIFY="journal")
        env.update(overrides)
        env["MARSCOM_MODE"] = "image"
        result = subprocess.run([ROOT / "mARScom-backup", "--scheduled"],
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        ids = [s.split()[3] for s in result.stdout.splitlines() if s.startswith("Recorded and verified ")]
        self.assertEqual(len(ids), 1, result.stdout)
        return ids[0]

    # Recovered methods follow.
    def test_foreign_media(self):
        self.create_station()
        subprocess.run(["xorriso", "-no_rc", "-as", "mkisofs", "-V", "OTHER",
                        "-o", self.media, self.db], check=True, capture_output=True)
        original = digest(self.media)
        self.call("backup", self.db, "first", success=False)
        self.call("restore", "--list", success=False)
        self.assertEqual(digest(self.media), original)
        self.media.write_bytes(b"unrelated data")
        self.call("backup", self.db, "second", success=False)
        self.assertEqual(self.media.read_bytes(), b"unrelated data")

    def test_multisession_wal(self):
        rows = [(i, "RX" if i % 2 == 0 else "ACK", bytes([i]) * 80)
                for i in range(50)]
        rows += [(50 + i, "TEL", bytes([i]) * 128) for i in range(24)]
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                PRAGMA wal_autocheckpoint=0;
                CREATE TABLE traffic(id INTEGER PRIMARY KEY, kind TEXT, payload BLOB);
                CREATE INDEX by_kind ON traffic(kind);
                PRAGMA user_version=14;
                PRAGMA wal_checkpoint(TRUNCATE);
            """)
            db.executemany("INSERT INTO traffic VALUES(?,?,?)", rows)
            db.commit()
            db.execute("DELETE FROM traffic")
            self.call("backup", self.db, "week-01")
            db.rollback()
            db.execute("INSERT INTO traffic VALUES(74, 'RX', x'42')")
            db.commit()
            self.call("backup", self.db, "week-02")
        self.db.unlink()
        self.assertEqual(self.call("restore", "--list").stdout, "week-01\nweek-02\n")
        for week, expected in [("week-02", rows + [(74, "RX", b"B")]), ("week-01", rows)]:
            self.call("restore", week, self.output)
            with closing(sqlite3.connect(self.output)) as db:
                self.assertEqual(db.execute("SELECT * FROM traffic ORDER BY id").fetchall(), expected)
            self.output.unlink()

        # Flip one byte in the latest compressed payload only.
        image = bytearray(self.media.read_bytes())
        offset = image.rindex(bytes.fromhex("28b52ffd"))
        image[offset + 10] ^= 1
        self.media.write_bytes(image)
        result = self.call("restore", "week-02", self.output, success=False)
        self.assertIn("checksum mismatch", result.stderr)
        self.assertFalse(self.output.exists())
        self.call("restore", "week-01", self.output)

    @unittest.skipUnless(os.getenv("MARSCOM_LARGE_TEST") == "1", "large synthetic workload")
    def test_aggregate(self):
        self.env["MARSCOM_IMAGE_SECTORS"] = str(4_700_000_000 // 2048)
        raw = self.folder / "expected.db"
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE t(id INTEGER PRIMARY KEY,kind TEXT,body BLOB);
                CREATE INDEX idx ON t(kind);
            """)
            for count, kind, size in [(838048, "MSG", 328), (8736, "TEL", 128)]:
                db.execute("""WITH RECURSIVE n(i) AS
                           (VALUES(1) UNION ALL SELECT i+1 FROM n WHERE i<?)
                           INSERT INTO t(kind,body) SELECT ?,zeroblob(?) FROM n""",
                           (count, kind, size))
            db.commit()
            db.execute("UPDATE t SET kind='UNCOMMITTED' WHERE id=1")
            subprocess.run([ROOT / "mARScom-backup", self.db, raw], check=True, capture_output=True)
            aggregate_id = self.scheduled(MARSCOM_PROFILE="aggregate")
            db.rollback()
            db.execute("DELETE FROM t")
            db.commit()
            self.call("backup", self.db, "after-delete")
        self.db.unlink()
        expected = digest(raw)
        raw.unlink()
        self.call("restore", aggregate_id, self.output)
        self.assertEqual(digest(self.output), expected)
        with closing(sqlite3.connect(self.output)) as db:
            self.assertEqual(db.execute("SELECT kind,count(*) FROM t GROUP BY kind").fetchall(),
                             [("MSG", 838048), ("TEL", 8736)])

    def test_weekly_rotation(self):
        # Exercise 26 appends per image. This tests ISO trees, not CD lead-outs.
        for disc in (1, 2):
            self.media = self.folder / f"disc-{disc}.iso"
            ids = []
            with closing(sqlite3.connect(self.db)) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, body BLOB)")
                for _ in range(26):
                    db.executemany("INSERT INTO log(body) VALUES(?)",
                                   [(bytes([i]) * (80 if i < 50 else 128),)
                                    for i in range(74)] * 7)
                    db.commit()
                    ids.append(self.scheduled())
            self.assertEqual(self.call("restore", "--list").stdout.splitlines(), ids)
            toc = subprocess.check_output(["xorriso", "-no_rc", "-indev",
                                           f"stdio:{self.media}", "-toc", "-end"],
                                          text=True, stderr=subprocess.DEVNULL)
            self.assertEqual(toc.count("ISO session  :"), 26)
            for week, backup_id in enumerate(ids, start=(disc - 1) * 26 + 1):
                self.call("restore", backup_id, self.output)
                with closing(sqlite3.connect(self.output)) as db:
                    self.assertEqual(db.execute("SELECT count(*) FROM log").fetchone(),
                                     (week * 7 * 74,))
                self.output.unlink()

    # Reconstructed tests. The original method bodies were incomplete or unavailable.
    def test_rejected_appends_leave_image_unchanged(self):
        self.create_station()
        self.call("backup", self.db, "first")
        original = digest(self.media)
        for name in ("first", "../unsafe", "a" * 65):
            self.call("backup", self.db, name, success=False)
            self.assertEqual(digest(self.media), original)
        self.call("restore", "missing", self.output, success=False)
        self.assertFalse(self.output.exists())
        self.output.write_bytes(b"keep")
        self.call("restore", "first", self.output, success=False)
        self.assertEqual(self.output.read_bytes(), b"keep")

    def stub(self, name, body):
        tool = self.folder / name
        tool.write_text("#!/bin/bash\n" + body + "\n")
        tool.chmod(0o700)
        self.env["PATH"] = str(self.folder) + os.pathsep + self.env["PATH"]

    def test_readback_failure_does_not_report_success(self):
        import shutil
        self.create_station()
        self.env["REAL_XORRISO"] = shutil.which("xorriso")
        self.stub("xorriso", 'for arg; do [[ $arg != -extract_single ]] || exit 32; done\n'
                             'exec "$REAL_XORRISO" "$@"')
        r = self.call("backup", self.db, "first", success=False)
        self.assertNotIn("Recorded and verified", r.stdout)
        self.assertIn("first", self.call("restore", "--list").stdout)

    def test_scheduled_mixed_compression(self):
        self.create_station()
        one = self.scheduled()
        two = self.scheduled(MARSCOM_COMPRESSION="none")
        for name in (one, two):
            self.call("restore", name, self.output)
            with closing(sqlite3.connect(self.output)) as c:
                self.assertEqual(c.execute("SELECT * FROM t").fetchall(), [(1,)])
            self.output.unlink()
        image = bytearray(self.media.read_bytes())
        image[image.rindex(b"SQLite format 3\x00") + 80] ^= 1
        self.media.write_bytes(image)
        r = self.call("restore", two, self.output, success=False)
        self.assertIn("checksum mismatch", r.stderr)
        self.assertFalse(self.output.exists())
        self.call("restore", one, self.output)

    def service(self, **changes):
        env = dict(self.env, RUNTIME_DIRECTORY=str(self.folder), MARSCOM_PROFILE="general",
                   MARSCOM_COMPRESSION="zstd", MARSCOM_DATABASE=str(self.db),
                   MARSCOM_TARGET=str(self.media), MARSCOM_NOTIFY="wall")
        env.update(changes)
        env["MARSCOM_MODE"] = "image"
        return subprocess.run([ROOT / "mARScom-backup", "--scheduled"], env=env,
                              capture_output=True, text=True)

    def test_scheduled_lock_and_settings(self):
        import fcntl
        self.create_station()
        self.stub("wall", 'cat >>"$TMPDIR/alerts"')
        fd = os.open(self.folder, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            r = self.service()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Another scheduled backup is running", r.stderr)
        finally:
            os.close(fd)
        for key in ("PROFILE", "COMPRESSION", "DATABASE", "TARGET", "NOTIFY"):
            self.assertNotEqual(self.service(**{"MARSCOM_" + key: "invalid"}).returncode, 0)
        self.assertIn("Backup failed", (self.folder / "alerts").read_text())
        self.assertFalse(self.media.exists())

    def test_scheduled_rotation(self):
        import re
        self.create_station()
        self.stub("wall", 'cat >>"$TMPDIR/alerts"')
        r = self.service()
        self.assertEqual(r.returncode, 0, r.stderr)
        needed = int(re.search(r"Session requires (\d+) sectors", r.stderr).group(1))
        before = digest(self.media)
        self.assertEqual(self.service(MARSCOM_IMAGE_SECTORS="1").returncode, 75)
        self.assertEqual(digest(self.media), before)
        self.assertIn("Replace the medium", (self.folder / "alerts").read_text())
        self.media = self.folder / "fresh.iso"
        r = self.service(MARSCOM_IMAGE_SECTORS=str(needed + 1))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Prepare replacement", (self.folder / "alerts").read_text())
~~~~
