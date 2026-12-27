# mARScom-log • Uno R3 isolated printer takeover

**Design for a preassembled kit.** A station operator plugs in labeled cables and checks two indicators. A supplier fits the shield, wires and tests the enclosure, and supplies the matched cables. The Uno and terminal shield are standard parts. The isolated driver and interlock assembly is a custom item requiring a quote and bench qualification. Do not order the switch until its manufacturer confirms the application.

## Operator card

Keep the original printer cable for bypass. Use this procedure only with a supplier-tested kit for the installed printer.

1. Finish the current job. With equipment switched off, move the existing printer cable from the PC to **PRINTER**. Connect the supplied straight-through cable from the PC parallel port to **PC**.
2. Connect the appliance USB lead to **HEARTBEAT**. Use the supplied isolated port only. Connect the labeled backup power leads. No bare wires, terminal adjustments, soldering or mains wiring are required.
3. Power the kit and printer first. Confirm **A / PC** and **READY**. Start the appliance and check a normal test line on paper. Leave the unit inhibited if either indicator is wrong.
4. After a Last Will, inspect the paper and call for service to clear the attempt latch. Never clear it just because there is no visible line. Partial delivery is possible.
5. If the unit stays on **B**, shows a fault or loses power, stop PC printing. With equipment off, restore the original printer cable directly to the PC. This bypass disables the watchdog printer path. Have the unit serviced before reconnecting.

## Supplier order and layout

| Qty | Item | Purpose and purchasing condition |
|---|---|---|
| 1 | [Arduino Uno R3](https://docs.arduino.cc/hardware/uno-rev3/) ATmega328P | 5 V, 16 MHz, USB-B. Specify R3, not R4. |
| 1 | [DFRobot Gravity Screw Shield V2 DFR0171](https://www.dfrobot.com/product-659.html) | Order assembled and installed. Terminate the harness at the factory. Provides terminals only, with no isolation. |
| 1 | [Olimex USB-ISO](https://www.olimex.com/Products/USB-Modules/Isolators/USB-ISO/) | Isolates the full-speed USB heartbeat. Vendor specifies 1000 VDC device isolation. Verify enumeration and loss of upstream power. |
| 1 | [Electro Standards Laboratories PathWay 7264, 305264](https://www.electrostandards.com/305264-7264-2-channel-db25-rs232-rs530-a-b-switch-214.html) | Candidate only. Both channels switch together, all 25 pins per channel, break-before-make relays, DB9 remote. Confirm SPP timing, pin loading, status interface and remote pinout in writing. |
| 1 | Isolated driver and arbiter assembly, detailed below | Supplier-built and tested. Include guarded switch controls, visible A/B and READY/FAULT, connectors, strain relief and case. |
| 1 set | Factory cable loom | For a DB25 female PC port, use a fully populated straight-through DB25 male–male lead. Provide matching B and COMMON leads, isolated status tap, DB9 remote loom, witness plugs and two USB leads. Confirm printer end against the original cable. |
| 1 set | Independent backed power | Approved external adapters for switch and Uno, isolated rails for interface domains, UPS for printer and kit. Size for actual printer surge. Never rely on the PC USB supply for survival. |

The vendor pages establish product features. They do not certify this combination or guarantee stock. Obtain the printer model, connector, SPP mode and electrical limits before finalizing. A four-relay shield leaves multiple PC outputs attached. A DB25 serial switch that shares pins 1 or 7 would tie together /STROBE or a data bit.

```text
PC LPT ── host guard ── A1  ┐
                           ├─ COMMON1 ── status tap ── printer
isolated gated driver ─ B1  ┘
       ▲                            │ isolated status
       │ isolated data and control  ▼
PC USB ── USB-ISO ── Uno R3 + DFR0171 ── interlock and remote
                                          │
                             channel 2 position witness
```

Here A1 and B1 in the diagram mean switch channel 1 ports. They are separate from the Uno analog header labels. Normal PC traffic passes through contacts without software forwarding. Only the selected source connects to the printer. No passive Y cable.

## Interface specification for the integrator

**Isolation boundary.** Keep the Uno and control electronics galvanically isolated from the appliance and printer signal circuits, including when B is selected. Use separate floating power domains for host sensing, printer status and B drivers. Use isolated DC/DC supplies with the required ratings, isolated remote contacts, and no common return through cable shields, USB, test leads or mounting hardware. Preserve protective earth. PC and printer intentionally share the normal LPT circuit in A. The goal is isolated watchdog electronics and physical disconnection of the unselected host. This is not a certified mains safety barrier.

**Candidate implementation.** For example, use two [TI ISO7760F](https://www.ti.com/product/ISO7760) six-channel devices toward B for eight data bits, /STROBE and positively asserted enable signals. Use another in the reverse direction for the five printer status signals at COMMON. Invert or qualify signals so a dead source inhibits drive, reports offline and cannot generate a strobe. Use local idle bias and hardware-gated [SN74AHCT541](https://www.ti.com/product/SN74AHCT541) buffers or printer-rated equivalents after checking load and termination. Provide isolated host sensing and a separate dry-contact interface to the DB9. Digital isolators do not supply isolated power. The supplier owns the circuit, insulation spacing, qualification and finished harness.

| Uno R3 | Function | Signal contract |
|---|---|---|
| D0, D1 | USB serial | Reserve for the onboard USB bridge, 9600 8N1. Keep the appliance port open. Test DTR resets and disable unintended automatic resets in the supplied kit. |
| D2 | /ACK | Isolated COMMON pin 10, falling edge interrupt |
| D3, D4 | REQUEST, DRIVE | Assert high. External pull-downs keep both off through reset. |
| D5 | /STROBE | B pin 1 through gated driver, idle high |
| D6–D13 | Bits 0–7 | B pins 2–9 in order. D13 is data, so use independent status lamps. Bootloader activity must never reach the printer. |
| A0 | GRANT | High only after confirmed safe transfer to B |
| A1 | SAFE AND PERMIT | External logic combines host safety with the pending trigger policy. Default low. |
| A2–A5 | BUSY, PAPER END, SELECT, /ERROR | Isolated COMMON pins 11, 12, 13, 15. Ready levels 0, 0, 1, 1. |

B pins 14, 16, 17 require /AUTOFEED high, /INIT high and /SELECTIN low in compatibility mode. Return pins 18–25 belong to the local B domain. Maintain safe idle levels at COMMON during contact travel. Sensing only at B would deadlock the readiness check while A is selected.

### Ownership and fault response

* Monitor host strobe edges and in-flight handshakes in hardware. Require a safe job boundary. The 100 ms quiet interval alone cannot establish one. On REQUEST assert PC-side BUSY, finish the current handshake, hold /ACK inactive toward the PC and refuse transfer on activity or stuck strobe.
* Use the manufacturer's DB9 remote commands. Fit passive, distinct A and B loopback plugs on channel 2 and sense them from COMMON2. Require a fresh A-to-B change, stable B witness, valid remote status, power-good and independently verified host isolation before GRANT. A witness proves only its own contacts. **Require an independent hardware host-output disconnect with monitored feedback** if the switch cannot positively prove isolation of the data path. Without proof keep GRANT low. Never substitute a fixed delay for feedback.
* Gate the B drivers in hardware with REQUEST, DRIVE, valid GRANT, authorization and power-good. Latch any loss off until release. After DRIVE falls and REQUEST clears, verify outputs disabled, restore A, verify position and safe control levels, then unblock the PC. Hold fault on ambiguous position. The 7264 retains its last position without power. Automatic unpowered return to A is unavailable. If required, specify a non-latching normally-A alternative before purchase.
* Independently supervise controller reset, stuck requests and power loss. Provide a bounded transfer watchdog. Confirm actual travel and debounce fit the simulated 250 ms limit. Do not enable the system until these conditions and the remaining Last Will policy are agreed.

## Qualification

Run `AVR_CORE=/absolute/path/to/avr firmware/tests/uno.sh /tmp/uno` from the repository root with the [cloud dependencies](README.md#cloud-build-and-simulation). The normal UnoMonitor.hex only monitors heartbeat. The second ELF uses the Uno pin map in simavr and the [14 printer scenarios](SIMULATION.md). The fixture models isolated logic levels, not physical contacts, USB reset behavior, voltage isolation or actual printer timing.

Before delivery the supplier must demonstrate the following on the exact installed hardware.

- Record isolation and continuity checks in both positions and during loss of power, including shields and supplies. Verify all lines and no backfeed. Agree the test voltage with the component manufacturers.
- Scope drive enables, /STROBE and /INIT through transitions, reset and brownout. Require no simultaneous drive, no false byte, and inhibition for a stuck contact, missing feedback, host traffic and PC recovery.
- Remove PC power during an armed run. Verify the Uno stays powered and retains qualification. Confirm one legible line on paper, no duplicate after reboot and successful PC printing after return. Repeat with paper out and missing ACK.
- Supply an acceptance record, labeled bypass instructions and a service procedure for EEPROM byte 0. The operator never needs to program the board.
