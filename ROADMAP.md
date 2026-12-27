# mARScom-log recovery roadmap

**Goal** — After the operating station fails without warning, restore its last verifiable state on an already functioning replacement host. The operator must be able to tell which messages survived, which are missing and which transmissions have an uncertain outcome. Assume no final flush, network connection or access to the original host.

## Five paths

| Path | Cadence | What it preserves | Current status |
|---|---|---|---|
| 1. Dot matrix printer | Each message and acknowledgement | Human-readable evidence and independent last will | Separate hardware and firmware work |
| 2. Protected FRAM recorder | Every record over fiber | Recent events outside the primary host | TEL0153 selected, bench validation pending |
| 3. Local Linux journal | Every record | Ordered history and pending work | SQLite prototype, history replay available |
| 4. Optical checkpoint | Once daily at 00:00 UTC | Machine-readable recovery point | Scheduling and physical recovery pending |
| 5. Finalized optical archive | Annually | Self-contained offline history for another reader | Proposed, media selection open |

A checkpoint covers the previous UTC day's records and any outstanding backlog. A finalized archive must be usable without the daily checkpoint media. Weekly recording remains an option to evaluate if the independent recorder can cover the longer gap.

## Station workload

Assume one 80-column row per message or summary and a 365-day year. Include acknowledgements in the message count. Archive hourly telemetry summaries rather than raw instrument samples.

| Quantity | Day | Year |
|---|---:|---:|
| Messages including acknowledgements | 50 | 18,250 |
| Hourly telemetry summaries | 24 | 8,760 |
| Total records | 74 | 27,010 |
| Daily checkpoints | 1 | 365 |
| Journal bytes with headers | 9,984 | 3,644,160 |

The [current format](FORMAT.md) uses 128 bytes per row and a 512-byte header per batch. The yearly estimate of 3.48 MiB excludes indexes, configuration snapshots, redundancy, filesystem and recording overhead. Recalculate when event encoding or traffic changes. Test bursts and missed checkpoints separately.

The 50 messages per day are a workload assumption. The existing [adaptive policy](policy.json) triggers at 50 critical rows, one hour, 32 KiB or specified urgent events. Those triggers remain in the prototype. A scheduled daily mode needs its own tests. Keep the [higher-traffic simulation](LIFETIME.md) as a stress case.

## What each path must demonstrate

### 1. Dot matrix printer

Print each message promptly with a stable identifier that can be matched to electronic records. Keep printing independent of storage failures. The separate last-will device owns failure detection and the final notice.

**Acceptance test** — Disable optical storage, interrupt the host mid-message and check the last complete printed identifier and the independent failure notice. Test paper-out and a stalled printer separately. Electronic capture must continue and the operator must see the fault.

### 2. Protected FRAM recorder

**Prototype transport** — Use two [DFRobot TEL0153 UART fiber transceivers](https://wiki.dfrobot.com/tel0153/) (DigiKey 1738-TEL0153-ND) and an all-dielectric duplex single-mode SC-to-SC patch cable. [Cross TX to RX](https://wiki.dfrobot.com/tel0153/docs/22331) at both UART interfaces and across the optical link. [Connect fiber before powering up](https://wiki.dfrobot.com/tel0153/docs/22332). Never look into a port or fiber end. Both endpoints require local power. Use USB bench power for the Uno and defer independent power design.

**Bench plan** — Keep the sender simulated. Start at 9,600 baud, 8N1, with the same 128-byte journal rows over wired TTL UART and then fiber. For an Uno R3, reserve D0/D1 for USB recovery and diagnostics. Try SoftwareSerial on D8 (RX) and D9 (TX) with one outstanding record at a time. Connect the local module's TX to D8, RX to D9 and ground to the Uno ground. Remove any temporary copper link between stations before testing isolation.

**Delivery** — The logger should validate each record, commit it to nonvolatile storage and verify it by readback before returning a storage acknowledgement over the second strand. Keep this separate from radio message acknowledgements. A missing reply leaves delivery uncertain. Test a lost reply by resending the identical record and verifying that only one copy is stored. Flag conflicting duplicates, gaps and impending overwrite. The target is the [Adafruit 4719 SPI FRAM breakout](https://www.adafruit.com/product/4719) (MB85RS4MT, 4 Mbit, 512 KiB).

**Storage bench plan** — Wire Uno R3 D10 to CS, D11 to MOSI, D12 to MISO and D13 to SCK. Use the breakout’s 5 V-compatible supply input and local ground. Use 32-bit byte offsets with three address bytes on SPI. Check for address aliasing across 0xFFFF/0x10000 and at 0x7FFFF before logging. Raw capacity is 4,096 rows of 128 bytes, or 55.35 days at 74 rows per day. Allow for commit metadata and burst traffic when measuring usable history.

**Acceptance test** — Model a missed daily checkpoint and loss of the host just before the following checkpoint. Recover at least 48 hours of baseline traffic (148 rows, 18,944 bytes before recorder overhead). Inject interrupted writes, duplicates, missing frames and wraparound. Report any gap and never present a partial record as complete. Measure usable retention under bursts before sizing hardware.

Fiber removes a conductive data path. EMP survivability requires separate physical testing of the complete enclosure, power system and interfaces.

### 3. Local Linux journal

Build on [capture and replay](README.md). Define stable stream and sequence identifiers, UTC timestamps, message identifiers and explicit events for receipt, queueing, transmission, acknowledgement and configuration changes. Keep the printable row as an output. Today replay restores history only.

**Acceptance test** — Restart after interrupted commits and replay the same input twice. Identical duplicates must have no effect. Reject conflicting records, report gaps and flag ambiguous transmission outcomes for operator review. Replay must never transmit a message.

### 4. Daily optical checkpoint

At midnight UTC, export all pending records through a recorded sequence boundary. Verify the saved bytes and chain before advancing the optical receipt. Keep unverified data queued, show the age of the last successful checkpoint and catch up after outages. Avoid blocking the printer or recorder.

**Acceptance test** — Simulate 365 daily batches and recover all 27,010 rows. Test restart across midnight, missed days, a full disc and a failed write. On hardware, interrupt a later append and prove the previous verified checkpoint remains recoverable on another reader. Measure actual session limits, overhead and media rotation before promising a year per disc.

### 5. Annual finalized optical archive

Create a separate, finalized volume containing the year's verified records, starting state, configuration history, integrity manifest, format description and offline recovery instructions. Preserve an independent copy of the expected final sequence and digest so a missing tail is detectable.

**Acceptance test** — Eject, reload on an independent reader and restore on a clean offline host. Compare counts, digests and reconstructed state against the source. Reject a damaged copy and detect a missing final batch. Document media identification, storage, periodic verification and migration.

## Build order and recovery drill

1. **First milestone** — Define the event format and build a reproducible 365-day workload for path 3. Share the same identifiers and expected results across all five paths.
2. **Recent history** — Exercise paths 1 and 2 in parallel. Simulate fiber loss and power cuts before sizing storage and selecting the power system.
3. **Offline recovery** — Prove path 5 using a file image first. Use that restore process to validate path 4 and qualify physical media separately.
4. **Station loss** — Remove the primary host from the exercise. Load the last finalized archive, apply later verified checkpoints, then merge the FRAM tail by stream and sequence. Reconcile unresolved events against paper. Report the last contiguous verified sequence, missing ranges, uncertain transmissions and elapsed recovery time before enabling communications.

If the recorder is unavailable, a successful daily schedule leaves up to one day's traffic since the last optical checkpoint. Missed checkpoints extend that interval. Paper can help reconcile messages, but may omit telemetry.

## Hardware decision

Defer the writer purchase. The [hardware log](HANDOFF.md) records three verified conventional burns out of six on the old Memorex stock and no verified packet recovery. M-DISC DVD remains a candidate for finalized archives. Evaluate daily append support independently. Compare media supply, replacement readers, Linux compatibility, restore success and cost per verified year before selecting equipment.
