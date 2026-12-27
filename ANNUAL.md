# Minimum checkpoint threshold for a 365-day disc

**N = 33** is the smallest passing value for the [reference mixed day](LIFETIME.md) and one modeled Memorex CD-R 52× in variable-length packet mode. This setting gives about four extra days. N = 35 gives about 24 extra days if a larger margin is useful. The operating default remains 50.

| Critical messages per checkpoint | Days to disc change | Margin over 365 days |
|---:|---:|---:|
| 30 | 358.70 | −6.30 |
| 31 | 348.35 | −16.65 |
| 32 | 358.36 | −6.64 |
| **33** | **368.91** | **+3.91** |
| 34 | 378.55 | +13.55 |
| 35 | 388.66 | +23.66 |
| 50 | 463.85 | +98.85 |

## How to interpret the cutoff

We swept every integer from 1 through 50 with the original start of day and arrival schedule. N counts critical rows, including acknowledgements. The 2,640 daily telemetry rows use space alongside the 2,496 critical rows. The one-hour timer and 32 KiB payload limit stay active. Each checkpoint costs seven linking sectors and a whole number of 2,048-byte data sectors including a 512-byte header. This rounding and time-triggered checkpoints make lifetime nonmonotonic. Even the best result below 33, at N = 30, fell short.

The simulated year contains 1,874,640 rows. The cutoff requires all rows from the first 365 days to fit, including an extra flush of any pending rows before year two. N = 33 leaves 3,519 sectors after this check, about 7.21 MB or 0.98% of the nominal 359,850-sector budget. The time to disc change is measured separately by continuing normal recording without a forced flush.

The [sweep CSV](results/annual.csv) contains all 50 sector projections. A blank year-end budget means the first disc was already exhausted. The [boundary runs](results/boundary.json) use the actual cloud checkpoint writer for N = 32 and 33, including recovery, checksums and an additional checkpoint on the second volume. The usual N = 50 simulation is unchanged.

## Reproduce

Run from the repository root using Python 3.10 or later. The first command projects sector consumption, and each subsequent command writes and recovers a temporary packet model. Allow 2 GB of temporary space per concurrent writer.

```sh
python3 annual.py
python3 full_disc.py --n 32
python3 full_disc.py --n 33
```

These results assume evenly spaced traffic within each shift and no extra fault, configuration, operator or shutdown checkpoints. A hardware test must establish actual packet overhead and persistence on the GU90N. Neither the 52× rating nor the simulation establishes field reliability. The experiment does not interact with the printer or the separate last-will device.
