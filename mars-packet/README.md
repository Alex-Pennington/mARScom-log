# mARScom • CD-R packet experiment 0.2

See [descending packet characterization](CHARACTERIZE.md) for the 300-to-1-sector experiment and simulation instructions.

**One newline can trigger one packet attempt.** CD-R variable-length packet mode permits repeated writes in one track. That removes the per-row cost of opening a new ISO session. The previous figure of 49 was a capacity estimate for a particular multisession strategy, not a CD-R format limit.

This is a separate Linux laboratory prototype. The existing mARScom CD-R v0.1 software and its disc format are unchanged. No real optical drive was present in the cloud. The original GU90N hardware trial consumed eight addresses and failed both reads. See the [handoff](../HANDOFF.md). The GU90N must accept the selected packet mode, persist small writes across idle periods and expose the unfinished track after the loss of the recording host. Until those tests pass, retain both paper and the live queue.

## Cloud results

18 automated tests passed. Two end-to-end file simulations filled the modeled disc and compared the SHA-256 of all recovered printer rows against their original input. Each packet issued a file sync, advanced the simulated address, read the payload back and checked its integrity. Both runs rejected one additional packet. A separate integration run mirrored the 60 synthetic rows from the earlier logger's SQLite queue and matched its recovered output byte for byte.

| Mode | Packets in model | Recovered rows | When a write starts |
|---|---:|---:|---|
| 1 row per packet | 43,556 | 43,556 | Each newline |
| 12 rows per packet | 43,556 | 522,672 | Every 12 lines or EOF |

A single row per minute would fill the modeled disc in about 30 days. At one row per second it would take about 12 hours. These are space calculations. Sustained packet throughput, drive wear and physical latency are unknown.

**Assumptions.** The Memorex CD-R 52× reference is assumed to be an 80-minute disc with a budget of 359,850 sectors. We withhold 11,400 sectors as a planning margin for a single session. The scenario uses one Mode 1 data sector and seven sectors for the link, run-in and run-out. The simple estimate is floor((359850 − 11400) / (1 + 7)). If the drive needs four payload sectors per write, the same model fits 31,677 one-row packets. At 32 payload sectors it fits 8,934. Actual track start, first packet cost, reserved areas, drive behavior and finalization requirements may differ. The 52× label does not predict flush time.

See [test output](results/tests.txt), [full runs](results/stress_final.txt) and [the hardware procedure](HARDWARE.md). The cloud stress timing is file I/O only.

## Try it without a drive

Linux with Python 3.10+ and the standard library is sufficient. Run in the extracted directory. Choose new filenames for each experiment.

```sh
python3 packets.py verify example/demo.pkt
python3 packets.py recover example/demo.pkt > check.txt
cmp check.txt example/recovered.txt
printf 'RX TEST ONE\nION SFI=142\n' | python3 packets.py create station.pkt --receipts > first.json
TIP=$(python3 -c 'import json;print(json.load(open("first.json"))["digest"])')
printf 'RX TEST TWO\n' | python3 packets.py append station.pkt --tip "$TIP" > second.json
python3 packets.py recover station.pkt
python3 packets.py capacity
python3 test_packets.py
```

* The model accepts up to 80 printable ASCII characters per line with LF or CRLF. The default processes each line immediately. Blank lines are preserved. Short lines are space padded. No printer escape codes. The logger assigns each row an independent sequence and UTC capture time.
* Use `--rows 12` on create or append to batch lines. The final incomplete group is emitted on EOF. Batching can lose unflushed rows if the process dies. Use `--width 4` to model four data sectors per write, repeating the same width for every operation on the file.
* The summary on stdout contains a digest of the last completed record group. With `--receipts`, individual readbacks are printed to stderr. Keep the latest trusted digest independently. Verify or recover with `--tip` to detect a missing whole tail. Append requires the previous digest. Never blindly re-feed input after an error.
* Normal recovery buffers output until validation succeeds. `salvage` emits only the contiguous verified prefix and exits nonzero on detected damage. An absent final packet can look like a complete shorter chain without an external receipt. Checksums detect accidental damage and provide no authentication or confidentiality.
* `python3 stress.py` runs both full scenarios in temporary sparse files. Allow 1 GB of temporary space. The model uses zero-filled holes to skip seven sectors between payloads. A .pkt file is neither a burnable ISO image nor a physical-sector dump. Do not burn it with an image writer.

## Connect the earlier capture queue

Use the SQLite spool created by the earlier `mars.py log` or installed `mars-cdr log`. The mirror opens it read-only. It never changes the v0.1 optical ledger. For a new experiment use a copy of a consistent test spool, or a fresh test capture.

```sh
python3 mirror.py station.db mirror.pkt --follow >> mirror-receipts.jsonl
```

Omit `--follow` for a single pass. The follower polls every 0.5 seconds and writes one packet per queued row. A restart compares every existing packet with the source before continuing. Run one mirror per target. Stop the follower before opening its model with another command. Capture may continue independently. There is no automatic hardware writer or operational radio connection.

## Recording layout

Each packet contains one MARSCD1 group as defined by journal.py. The 512-byte ASCII header identifies the stream, sequence range, packet number and previous group digest. Each 128-byte row includes a 12-digit sequence number, UTC timestamp, intact 80-column payload and CRC32. The first data sector therefore fits exactly 12 rows with header. Spare space is NUL padded. Packets are chained by SHA-256 of the unpadded group. The hardware experiment uses a raw data track without a filesystem. Its reader addresses one data extent at a time, avoiding inter-packet gaps. A regular desktop mount is not expected.

## Why a separate transport?

The Linux [packet driver documentation](https://www.kernel.org/doc/html/v6.1/cdrom/packet-writing.html) and [driver implementation](https://github.com/torvalds/linux/blob/v6.1/drivers/block/pktcdvd.c) describe the rewritable-media path. The libburn 1.5.6 development header explicitly marks BURN_WRITE_PACKET unsupported. The new experiment uses Linux SG_IO directly. Background references include [CD-R FAQ 6-3](https://www.cdrfaq.org/faq06.html#S6-3), [cdrecord MMC write settings](https://github.com/clausecker/schilytools/blob/master/cdrecord/drv_mmc.c) and [its packet address handling](https://github.com/clausecker/schilytools/blob/master/cdrecord/wm_packet.c). These references establish the mechanism, not GU90N compatibility.
