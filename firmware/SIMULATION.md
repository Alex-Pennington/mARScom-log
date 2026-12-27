# Parallel printer takeover simulation

Run the [cloud build](README.md#cloud-build-and-simulation) on Linux. The ordinary HEX remains a passive serial monitor. The test script builds a second ATmega2560 ELF with LASTWILL_SIM in a temporary directory and exercises its GPIO in simavr. Do not flash the simulated interface onto a board connected to a PC. The wiring below is a proposed contract with a separate hardware interlock.

## Trigger and record

After three qualifying heartbeats and five seconds of silence, require an independent PERMIT input, SAFE and a ready printer continuously for 100 ms. PERMIT represents the still undecided additional policy. A single accepted heartbeat cancels a pending takeover before the first strobe. Once the first byte is sent, heartbeat recovery alone does not interrupt the line. Revoking PERMIT or SAFE stops transmission.

The virtual printer captures this provisional ASCII line with leading and trailing CR LF, 52 bytes total. It fits an 80-column log and makes no claim about the cause of failure.

```text
mARScom-log LAST WILL - APPLIANCE HEARTBEAT LOST
```

## Interlock contract

| Mega pin | Signal | Meaning |
|---|---|---|
| D22–29 (PA0–7) | Data | Bit 0 first in pin order, through gated buffers |
| D37 (PC0) | REQUEST | Ask the arbiter to block PC transfers and isolate the host |
| D36 (PC1) | DRIVE | Ask for output enable while granted |
| D35 (PC2) | /STROBE | Idle high, pulse low after data setup |
| A8 (PK0) | GRANT | Positive isolation feedback, low before a request |
| A9 (PK1) | SAFE | Quiescent host before request, safe to continue while isolated |
| A10 (PK2) | PERMIT | External authorization, default low |
| A11–14 (PK3–6) | BUSY, PAPER END, SELECT, /ERROR | Ready at low, low, high, high |
| D2 (PE4) | /ACK | Idle high, falling edge interrupt |

The arbiter must latch short host activity, block new work, complete any outstanding handshake, then open the PC path before granting. Maintain /INIT high, /AUTOFEED high and /SELECTIN low on the printer side during takeover. Hardware must gate drives with power-good, isolation feedback, REQUEST and DRIVE. Grant loss must cut drive asynchronously and latch the fault until release. Only restore the host after confirming driver disable and safe strobe levels. A plain parallel splitter cannot do this.

## Transaction and failure behavior

1. Request isolation with data inputs and strobe idle. Allow 250 ms for grant and printer readiness.
2. Write and verify EEPROM byte 0 before enabling the buffers. Only erased 0xFF allows a new attempt. This favors duplicate prevention and may suppress a record after a power loss before the first byte. No automatic clearing is implemented.
3. Present data for at least 20 µs, pulse /STROBE low for about 10 µs, then hold for at least 20 µs. Require an ACK edge followed by idle /ACK and ready status within 100 ms per byte. Do not retry an uncertain byte.
4. Drop DRIVE, return PA to input and wait 100 µs before dropping REQUEST. Lock after any request for this boot. If the marker was written, reboot also stays locked pending service.

Inspect results.txt and printed.txt in the output directory. The harness forks a common running AVR snapshot before timeout, supplies printer status and grant, samples GPIO roughly every 4 µs, compares each byte, and checks release ordering. Deadline checks use AVR cycles. It resets the successful device with EEPROM intact and repeats the outage.

The model assumes the arbiter provides truthful feedback. It does not validate physical switch timing, transient faults between samples, electrical contention, printer escape state, actual paper output, or PC spooler recovery. Verify those on the bench with the actual printer and isolation circuit. Final wording, trigger policy, incident reset procedure and printer timing remain open.

The test arbiter models a PC that keeps driving its side of the switch. On a normal request it blocks the host, opens the host connection after 500 µs, then asserts grant at 1 ms. It waits another 500 µs after request release to restore the PC. These are fixture delays. The test checks the host path is disconnected whenever DRIVE is asserted and restored at the end of every case.

| Injected condition | Expected printer traffic |
|---|---|
| Authorized timeout, or heartbeat returning during the first handshake | One complete record |
| Prior attempt after reset, no permit, active host, paper out, busy, offline, fault or /ACK held low | No request, no bytes |
| No isolation grant or heartbeat returning before grant | One request, no bytes |
| Loss of grant or missing ACK after first strobe | One byte, no retry, delivery uncertain |
