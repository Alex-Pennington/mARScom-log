# Adaptive checkpoint cloud validation

**34 tests passed** under Linux with Python 3.12 and xorriso 1.5.6. [Full test output](results/tests.txt)

The comparison generated identical 2,500 numbered RX messages for each backend, checkpointed every 50, then read every volume in order, checked the final receipt and compared every restored byte with the original input.

| CD-R model | Verified rows | Checkpoints | Virtual discs | Estimated sectors charged across discs |
|---|---:|---:|---:|---:|
| Variable-length packet | 2,500 | 50 | 1 | 11,950 |
| ISO multisession | 2,500 | 50 | 2 | 369,200 |

The packet result includes one 11,400-sector allowance and 550 sectors for 50 packets. The ISO result includes overhead for opening two volumes. Both queues ended empty. A separate test confirmed 100 packet checkpoints on one model with the 5,001st row pending.

Other checks cover 49 versus 50 critical messages with telemetry interleaved, configurable N, idle timeout, size, configuration, recorded fault, shutdown, manual flush, interrupted receipt update, bad readback, recovery on a replacement host, idempotent replay, disc rotation and sequence gaps.

The physical reference is a Memorex CD-R 52× assumed to be 700 MB / 80 minutes. Sector charges are estimates. A real GU90N must still demonstrate variable-packet support, actual writable address increments, independent reading of unfinished tracks and persistence after loss of power. The printer's separate last-will hardware was not exercised.
