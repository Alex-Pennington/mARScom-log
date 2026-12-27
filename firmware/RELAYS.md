# Option 2 • Normally closed relay interface for the Uno R3

**Bench prototype for a forward-only SPP printer.** No serial printer input, printer modification or commercial A/B box is required. Six non-latching DPDT signal relays select the twelve host outputs. A seventh diverts acknowledgment and busy status during takeover. The Uno sends the record. A second inexpensive ATmega328P board sequences the coils independently of the Uno's byte loop.

**Limits before connecting station equipment.** These contacts interrupt individual signal paths. DB25 returns and some status signals remain connected. This is not galvanic isolation of the PC, printer and Uno. The timer assumes healthy break-before-make contacts. It cannot certify that a contact opened. Full power loss can reconnect a low PC strobe and clock garbage. Use a dummy load until switch timing, status voltage, power sequencing and the real printer have been qualified. If guaranteed isolation or clean handback during any blackout is required, this prototype does not meet it.

## Parts for a ham bench

| Qty | Candidate | Function |
|---|---|---|
| 1 each | Uno R3, classic 5 V Nano or compatible ATmega328P board | Heartbeat and print controller, relay sequencer |
| 7 | Panasonic TQ2-12V or equivalent non-latching 2 Form C dry-circuit signal relay | Check footprint, polarity, coil pickup, low-level contact rating and non-shorting action against the exact part. Avoid mains relay boards. |
| 1 | ULN2803A DIP-18 | One sink per coil, internal suppression diodes |
| 1 each | 74HCT541, 74HCT688 | Data drive and printer-side byte comparison |
| As needed | 74HCT14, 74HCT32, 74HCT08, protected high-impedance receivers, voltage supervisor | Inversion, gating, power-good and input conditioning. Verify partial-power behavior. |
| 2 | Fully populated DB25 breakouts, PC-facing male, printer-cable-facing female | Straight-through orientation, check pin numbers by continuity |
| 1 set | Perfboard, sockets, keyed harness, enclosure, fuse, arm switch, pull resistors, bypass capacitors | Keep coil currents out of the signal return path |
| 1 set | Independent backed 12 V supply and regulated 5 V buck, isolated USB heartbeat adapter | Size for all seven coils plus boards and logic. Power the printer separately on backup. |

Buy the actual relay before drilling. Use the manufacturer's bottom view for its pin numbers. The tables below specify contact names to avoid mirroring a footprint. Budget the relay bank separately from the enclosure, USB isolator and backup supply. No current distributor prices or all-in cost have been verified.

## Wiring by contact

For K1–K6 connect **COM to printer**, **NC to corresponding PC pin**, **NO to takeover source**. Pin numbers are DB25, not Centronics 36. D0 here means printer data bit zero.

| Relay | Pole A | Pole B | NO sources, in order |
|---|---|---|---|
| K1 | 2 D0 | 3 D1 | Buffered Uno D6, D7 |
| K2 | 4 D2 | 5 D3 | Buffered D8, D9 |
| K3 | 6 D4 | 7 D5 | Buffered D10, D11 |
| K4 | 8 D6 | 9 D7 | Buffered D12, D13 |
| K5 | 14 /AUTOFEED | 17 /SELECTIN | Logic high, low |
| K6 | 1 /STROBE | 16 /INIT | Gated strobe, logic high |
| K7 | 10 /ACK | 11 BUSY | Both high toward PC, **COM to PC**, NC to printer |

K7 reverses the other relays' orientation. Use independent current-limited high levels compatible with the PC input rail. Avoid feeding the PC when off. Keep printer-side /ACK and BUSY available to both controllers. Pass 12 PAPER END, 13 SELECT, 15 /ERROR and 18–25 returns straight through. Sense the printer side via buffered inputs. Provide defined idle-high bias on /STROBE, /INIT and /ACK through open intervals, including while this box is unpowered. Confirm the printer's internal pull-ups or use a printer-referenced supply. Do not assume 5 V tolerance or tie a live source to an unpowered input.

### Control wiring

| Net | Connections |
|---|---|
| Heartbeat | Appliance through isolated USB to Uno, 9600 8N1, HB plus LF once per second. Prevent DTR resets. Reserve Uno D0/D1. |
| REQUEST | Uno D3 to Nano D4 |
| DRIVE and /STROBE | Uno D4 and D5 to output gating below |
| Printer status | Uno D2 /ACK, A2 BUSY, A3 PAPER END, A4 SELECT, A5 /ERROR |
| PC-side activity | Nano D2 PC /STROBE, D3 PC /INIT, before K6. Both idle high. |
| Permission | Nano D5 active high through arm contact, 10 kΩ pull-down. Represents future policy. Leave open outside the bench. |
| Handshake | Nano D6 printer /ACK, D7 printer BUSY |
| Coil commands | Nano D8 → ULN input 1 → K7, D9 → input 2 → K6, D10 → inputs 3–7 → K1–K5 respectively. Check aggregate input current. |
| Window and permission | Nano D11 → Uno A0, D12 → Uno A1. A0 is a timed window only. |
| Relay supply | ULN pin 9 ground, pin 10 COM to fused +12 V. Inputs 1–7 use pins 1–7, corresponding sinks 18–12. Each coil goes from +12 V to its own sink. |

Use 10 kΩ pull-downs on request, drive, coil commands, window and permission. Pull the Uno strobe command high. Decouple each logic IC locally with 100 nF and provide bulk capacitance near the relay bank. Use regulated rails, not raw station battery voltage. Keep flyback loops short. Check the pickup margin after ULN voltage drop. Use a fused low-voltage feed and separate board power from the appliance. Route the printer cable away from RF feed lines.

**Logic to implement on perfboard** (active-high terms unless prefixed with /)

```text
ENABLE = power_good AND ARM AND REQUEST AND DRIVE AND WINDOW AND permission
both /OE pins of 74HCT541 = NOT ENABLE
74HCT688 compares Uno D6..13 against printer pins 2..9, comparator /G low
K6-A NO = Uno /STROBE OR comparator_mismatch OR NOT ENABLE
```

Keep output enables pulled inactive during reset. Use input receivers rated for the measured voltages and power-off conditions. The comparator's active-low equality output is high on mismatch. It checks the byte, not contact isolation. A stuck contact carrying a matching bit is invisible. Check propagation, glitches, bias and loading with a scope. Do not use comparator equality as a substitute for confirmed isolation.

## Sequence

1. With no power, PC signals pass through NC. With power, require heartbeat qualification, five seconds of loss, arm permission, idle printer and quiet PC controls. A gap does not prove a job ended. Use only where a separate job-boundary condition can authorize takeover.
2. At request, K7 blocks PC status. At 30 ms K6 removes the PC strobe and reset. At 60 ms K1–K5 select data and control. At 90 ms the Nano grants the timed window. The Uno records the attempt in EEPROM before strobing. The test message is 52 bytes including leading and trailing CR LF.
3. On release, revoke the window first. Wait 30 ms between dropping K1–K5, K6 and K7. While powered, hold K6 off the host if its controls are still active. Cut the window after six seconds even with a stuck request. A stalled sequencer itself requires independent watchdog protection before deployment.
4. A lost supply bypasses all timing. The relays spring back at different speeds. A backed supply mitigates this risk but does not eliminate it. With the PC strobe stuck low, a normally closed return and guaranteed suppression of false edges are incompatible without additional independent gating. If that failure must be tolerated, use a separately powered latched strobe inhibit with deliberate reset.

## Verification

Run `AVR_CORE=/absolute/path/to/avr firmware/tests/uno.sh /tmp/relay` using the [build dependencies](README.md#cloud-build-and-simulation). The ordinary Uno HEX stays passive. RelayGuard also defaults to monitor-only. The script compiles the Nano fixture with RELAY_FIXTURE and runs its shared guard_step logic on the host alongside the actual simulated Uno ELF. Nano GPIO, interrupts and analog circuits are not emulated. The fixture drives permission, readiness and activity as test inputs. The CSV records command edges relative to request, not measured physical contacts.

The contact model uses 2–15 ms travel start, a 0.5 ms open interval and three bounces over 3 ms. These are synthetic assumptions. Tests include a byte mismatch, power loss after the third strobe with an idle host, and a separate negative control with the host held low. Test results describe only these envelopes.

**Bench order** — With both DB25 cables removed, verify all NC paths and absence of shorts. Energize each coil separately and verify NO/NC orientation. Use a dummy printer and logic analyzer to measure pickup and diode-delayed release over supply and temperature. Confirm all poles settle inside 30 ms with margin, then test mismatched data, stuck controls, unpowered ports, reset, RF exposure and brownout. Verify /INIT stays high and every printed byte corresponds to one strobe. Finish with a disposable test page and ordinary PC job before and after takeover. Keep the original printer cable as a manual bypass.
