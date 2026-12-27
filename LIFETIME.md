# Memorex CD-R lifetime at N = 50

**The packet simulation requested its next disc after 463.85 days.** ISO multisession reached the same point after 23 hours 31 minutes. Both runs used the same repeating synthetic traffic. This measures time until the next checkpoint cannot fit, not shelf life.

## Workload

| Daily period | Hours | Critical messages/hour | Telemetry rows/hour |
|---|---:|---:|---:|
| Quiet | 8 | 12 | 60 |
| Routine | 15 | 120 | 120 |
| Busy | 1 | 600 | 360 |

The day starts with the quiet shift. The model spaces traffic evenly within each shift. Each day contains 2,496 critical rows split equally among RX, TX and ACK, plus 2,640 telemetry rows split equally among ION, SEI and TEL. Each row contains 80 printable columns and takes 128 archived bytes. One row counts as one message. No faults, shutdowns, configuration changes or operator flushes were injected. A minute-scale telemetry summary and a raw seismic stream have very different storage requirements.

## Results on disc one

| Measurement | Packet | ISO |
|---|---:|---:|
| First request for disc two | 463 days, 20:29:30 | 23:31:00 |
| Last verified checkpoint on disc one | 463 days, 20:04:30 | 23:26:00 |
| Critical messages | 1,157,194 | 2,157 |
| Telemetry rows | 1,224,249 | 2,436 |
| Total records verified | 2,381,443 | 4,593 |
| Checkpoints at 50 messages | 22,253 | 41 |
| One-hour checkpoints | 3,480 | 8 |
| Remaining modeled sectors | 8 | 2,227 |
| Rows in the first checkpoint on disc two | 100 | 80 |

The 32 KiB payload limit never triggered under the mixed schedule. Both runs built actual files with the repository checkpoint worker and a simulated clock. The harness jumps to the next eligible event, inserts that group into SQLite and calls the worker. Each run performed readback, verified the entire disc-one chain and matched the hash of the recovered rows against the original input. It also checked continuity into disc two. The earlier sector-only projection matched packet rollover to the second.

## Sensitivity to sustained load

These additional scenarios apply sector accounting only. Each rate holds for 24 hours a day.

| Critical/hour | Telemetry/hour | Packet days until change |
|---:|---:|---:|
| 12 | 60 | 1,226.72 |
| 120 | 120 | 432.12 |
| 600 | 360 | 93.07 |
| 120 | 3,600 | 41.63 |
| 3,600 | 120 | 18.33 |

## Reproduction and limits

Run from the repository root with Python 3.10 or later. The ISO run requires xorriso. Allow at least 2 GB of temporary space. Temporary images are discarded after verification.

```sh
python3 full_disc.py
python3 full_disc.py --iso
python3 sensitivity.py
python3 -m unittest -v
```

See [machine-readable results](results/full-disc.json) and [sector assumptions](FORMAT.md). The reference disc is assumed to be 700 MB / 80 minutes, with 359,850 sectors. Packet mode charges 11,400 reserved sectors once, then seven link sectors plus the rounded-up payload and header per checkpoint. ISO mode charges per-session overhead. The byte size of an emulated ISO file excludes physical lead-in and lead-out areas.

This is a capacity forecast. The Memorex 52× rating does not establish small-write speed or packet support. It assumes successful writes without real-time backlogs or interruptions. The GU90N still needs testing for variable-length recording, idle recovery and independent readback of an unfinished track. The separate last-will device has no role in these measurements.
