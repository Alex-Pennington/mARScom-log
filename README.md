# mARScom-log

See the [five-path recovery roadmap](ROADMAP.md) for the station workload, daily checkpoints and annual archive plan. The instructions below describe the existing prototype.

Linux prototype for adaptive optical checkpoints. The local journal keeps each 80-column line. A separate worker saves contiguous groups of records whenever a recovery threshold is reached. **N defaults to 50 critical messages.** The Memorex CD-R 52× is the reference medium for the cloud simulations.

The printer and its independent last-will device operate outside this program. Neither needs the optical worker to respond. The worker emits a verified position for reconciliation. It never prints a last will, commands the device or assumes the computer can flush during a catastrophic failure.

## Try it on Linux

Use Python 3.10 or later. Packet modeling needs only the standard library. Install xorriso for ISO images and the full suite, for example with `sudo apt install xorriso` on Debian. Use a fresh directory or new filenames for every new stream.

```sh
python3 mars.py simulate 125 | python3 mars.py log station.db
python3 checkpoint.py station.db disc.pkt
python3 mars.py status station.db
python3 checkpoint.py station.db disc.pkt --flush
python3 mars.py verify disc.pkt
python3 mars.py recover disc.pkt > recovered.txt
```

The simulated stream contains ION and SEI telemetry. Critical message 50 falls at row 82. The first run leaves 43 rows pending. The operator flush saves the remainder. To try ISO multisession, repeat with a fresh database and a .iso target. Never use the same spool for two independent output formats.

## Configure the worker

Set **critical_messages** in [policy.json](policy.json) or pass `--n 25` for an individual run. Use `--config other.json` to load a complete alternative policy. Restart the worker after editing the file. A checkpoint covers all records through the first applicable trigger, including telemetry.

| Trigger | Initial setting |
|---|---|
| Critical messages | 50 since the previous verified position |
| Age | 3,600 seconds from the oldest queued record, including idle periods |
| Data volume | 32,768 payload bytes, or 256 structured records |
| Immediate journal entries | CONFIG, CFG, SHUTDOWN and FAULT |
| Operator | --flush once or SIGUSR1 to the running worker |
| Orderly worker stop | SIGINT or SIGTERM flushes the current queue snapshot |

The clock and size values are starting assumptions. One critical input row represents one message. Feed printable ASCII up to 80 characters with LF or CRLF before printer controls. The parser reads the first tag, skipping an optional decimal sequence and optional SYS prefix. It ignores case. ION, SEI and TEL are routine telemetry. Unknown tags count as critical. To signal a fault through the journal, use a line such as `SYS FAULT battery`. Raw telemetry values are never interpreted as hardware alarms. Multi-line messages need upstream grouping or an explicit adapter.

## Run independently

Start capture and the worker in separate processes. The first command reads stdin until EOF. Supply the station's journal feed in place of the terminal. Use an independent queue for the printer.

```sh
python3 mars.py log station.db
python3 checkpoint.py station.db disc.pkt --watch >> receipts.jsonl
```

The worker polls every 0.5 seconds. Use only one worker and one target per spool. The older `mars.py watch` is a fixed row-count test tool. Do not run both. Stop producers before orderly shutdown if all input must be included. The worker never writes an empty checkpoint. Output is a JSON line after successful readback and SQLite receipt update. The short marker gives the volume, checkpoint and last covered journal sequence. Store full digests independently to detect a missing tail.

**N is a trigger, not a guarantee of maximum loss.** During a write or outage the queue can grow beyond N. Watch the process exit status, last successful receipt and queued count. Missing media, a bad readback or a filesystem error stops the worker. Independent ingestion can continue while space is available. Preserve the database and its WAL. Resolve the error and restart with the same target. An exact unreceipted batch is reconciled on retry. Preserve damaged partial models for inspection, as automatic repair is intentionally absent.

## Choose a model and recover

* **.pkt** simulates one variable-length packet per checkpoint. A 50-row checkpoint needs four data sectors plus seven modeled link sectors. It checks the previous packet on append. Run full verification periodically to detect older corruption. This is a sparse model file. Do not burn it as an ISO.
* **.iso** uses xorriso to grow actual ISO images with emulated sessions. The software charges estimated CD-R overhead. Its physical CD-R characteristics have not been measured.
* The worker accepts regular file targets only. The separate legacy `mars.py commit --burn` command is an experimental manual ISO writer and is outside the cloud tests. No equipment, EMP resistance, unclosed-track behavior or physical media longevity has been qualified.
* Automatic model rotation creates disc-0002.pkt, disc-0003.pkt and so on before splitting a checkpoint across volumes. Retain all volumes. Keep the basename, format and policy consistent during recovery.

Use the digest from the last independently retained receipt as TIP. Give the volume paths in order. For a single volume omit disc-0002.pkt.

```sh
python3 mars.py verify disc.pkt disc-0002.pkt --tip "$TIP"
python3 mars.py recover disc.pkt disc-0002.pkt --tip "$TIP" > restored.txt
python3 mars.py replay history.db disc.pkt disc-0002.pkt --tip "$TIP"
python3 mars.py resume replacement.db disc.pkt disc-0002.pkt --tip "$TIP"
```

Replay imports only verified rows into an isolated SQLite history table. Duplicate stream and sequence pairs must agree. Resume creates a new queue and continues numbering. Retire the previous writer first. Reconcile subsequent critical messages with the paper record. These operations recover the journal only. No radio transmissions or application queue transitions are inferred from text. The archive is plaintext.

## Reproduce cloud results

```sh
python3 -m unittest -v
python3 experiment.py
```

See [test results](RESULTS.md), [format notes](FORMAT.md) and [the Memorex CD-R comparison](results/experiment.jsonl).

See the [full-disc simulation](LIFETIME.md) for the N = 50 mixed workload, measured rollover and recovery results, and traffic-rate sensitivity.

See the [annual threshold sweep](ANNUAL.md) for the smallest N that fits the reference year on one modeled packet disc.

## GU90N packet testing kit

The [standalone v0.2 kit](mars-packet/README.md) includes a Linux read-only survey, bench tests and a fixed-stride packet simulator. It is separate from the adaptive checkpoint worker. Keep the two simulators' .pkt files separate.

From the repository root, identify the drive and substitute its device path below. Insert a spare blank Memorex CD-R before surveying.

```sh
lsblk -d -o NAME,TYPE,VENDOR,MODEL,REV
python3 mars-packet/bench.py survey /dev/sr0
```

The survey performs no writes. Review the output before proceeding to the [hardware test procedure](mars-packet/HARDWARE.md). The optional trial permanently consumes a blank CD-R.
