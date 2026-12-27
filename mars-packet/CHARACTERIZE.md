# GU90N variable-packet characterization

**Current task for Munin is simulation only. Preserve the loaded disc.** The original one-sector trial failed both reads. This experiment uses a fresh disc only after separate authorization.

## Reproduce in memory

From `mars-packet/` with Python 3.10 or later on Linux, use a new log path on each run.

```sh
python3 -m unittest discover -v
out=$(mktemp -d) && python3 characterize.py simulate --log "$out/sweep.jsonl"
```

The simulation uses the same command builder, write parameters and verification logic as the hardware path. It models 359,844 free sectors, seven linkage sectors per packet, perfect storage and no wall-clock wait. Repeated reads simulate the delayed check. It cannot model optical errors, power loss, controller limits or persistence. To test a shorter sequence, add e.g. `--sizes 300 64 1`. Sequences begin at 300 by default or explicitly at 64 and descend through a subset of the table.

| Payload sectors | KiB | Start LBA | Expected next address |
|---:|---:|---:|---:|
| 300 | 600 | 0 | 307 |
| 256 | 512 | 307 | 570 |
| 128 | 256 | 570 | 705 |
| 64 | 128 | 705 | 776 |
| 32 | 64 | 776 | 815 |
| 16 | 32 | 815 | 838 |
| 8 | 16 | 838 | 853 |
| 4 | 8 | 853 | 864 |
| 2 | 4 | 864 | 873 |
| 1 | 2 | 873 | 881 |

This table assumes the full sweep. The expected result is 811 payload sectors, 70 linkage sectors, 358,963 free sectors and 65 successful reads (10 immediate, 10 repeat, 45 checking earlier packets). A shorter sequence changes later addresses.

[MMC-3 draft 10g](https://www.13thmonkey.org/documentation/SCSI/mmc3r10g.pdf) §5.3 specifies four seconds as the minimum for a closed CD track. At 75 sectors per second this suggests a 300-sector starting experiment. It gives no guarantee about open-track readability. Figure 11 in §4.2.3.9 explains the seven linkage sectors. A single WRITE(10) tests one host request. The drive may manage its physical recording internally. The address checks test the assumed geometry.

## Check host limits without opening the drive

On Gangleri, if the known writer is still sr0, read only these kernel attributes.

```sh
cat /sys/class/block/sr0/device/model /sys/class/block/sr0/device/rev
grep . /sys/class/block/sr0/queue/{max_hw_sectors_kb,max_sectors_kb}
```

The hardware path conservatively requires both reported values to be at least the largest transfer in the selected plan (600 KiB by default, 128 KiB for a 64-sector start). Lower values stop the run before mode selection. Report missing or low limits without changing settings or splitting the write. Passing this check cannot guarantee SG_IO or firmware acceptance.

## Gangleri 128 KiB experiment

Gangleri reported 128 KiB for both queue limits. The default plan still stops on this host. The following separate simulation starts with one 64-sector request on a blank modeled disc. It never splits a 300-sector transfer.

```sh
out=$(mktemp -d) && python3 characterize.py simulate --sizes 64 32 16 8 4 2 1 --log "$out/small.jsonl"
```

Expected next addresses are 71, 110, 133, 148, 159, 168 and 176. Expect 127 payload sectors, 49 linkage sectors, 359,668 free sectors and 35 comparisons. The experiment tests smaller packets on a short open track. The entire plan stays below 300 sector times. It cannot establish the effect of a longer recorded prefix.

For any separately authorized hardware experiment with this geometry, supply the same explicit sizes to burn and verify. A standalone 64-sector baseline uses only `--sizes 64`. There is no automatic fallback when a request exceeds the queue.

## Future hardware procedure requiring separate approval

A burn consumes one fresh blank CD-R and leaves the track open. Ejecting the original may change its metadata. Obtain operator approval for the media change and the precise sweep first. Use stable power, no automount or competing users, and a confirmed GU90N A1C3. Check physical media and run the read-only blank-disc survey from [HARDWARE.md](HARDWARE.md) section 1 on the new disc. Stop on any discrepancy. Keep logs on independent storage.

Only for a separately approved full sweep, the invocation from this directory is

```sh
out=$(mktemp -d) && python3 characterize.py burn --device /dev/sr0 --burn-blank-gu90n-cdr --log "$out/burn.jsonl"
```

A baseline-only approval requires adding `--sizes 300`. There is no resume. Each burn starts on blank media. The first failure ends the run. Do not retry, close, eject or reset. Retain logs and return results for review.

Each sector carries a MARSCHAR1 header with packet address, width, offset and LBA, followed by reproducible SHAKE-256 bytes. This synthetic format is independent of the logger. Each intent is flushed to the log before WRITE(10). After blocking sync and track checks the utility compares all bytes and SHA-256, repeats after five seconds (configurable with `--delay`), then checks every previous packet. JSONL logs include command bytes, timing, metadata responses, hashes, positions and errors. A missing pass entry can still mean media was consumed. Preserve stderr if a system call or log operation fails.

For a separately requested recovery check, `python3 characterize.py verify --device /dev/sr0 --log NEW.jsonl` opens read-only and regenerates the expected sequence. Use exactly the original sizes or a confirmed successful prefix via `--sizes`. Check disc identity separately because deterministic runs share the same patterns. No eject, power cycle, finalization or restart is automated.

A small packet passing late in this sweep demonstrates behavior after a long recorded prefix. It does not establish a reliable first packet size, durability, or cross-drive recovery. Confirm promising sizes on independent media before choosing a logger policy.
