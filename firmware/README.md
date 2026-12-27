# mARScom-log Last Will watchdog

[Option 2 • Uno and normally closed signal relays](RELAYS.md) — parallel-only bench prototype and simulation.
[Uno R3 isolated installation and simulation](UNO.md) • The Mega wiring below is a separate reference.
**Revision B • Passive firmware plus a separate [takeover simulation](SIMULATION.md).** In the normal build, the Arduino can detect loss of the appliance heartbeat and indicate it locally. It never requests printer control. A missing heartbeat can mean a broken serial cable, a planned shutdown or a stalled application. The policy for deciding when to print remains open.

## Physical arrangement

```text
Appliance TX ── matched serial receiver ──────────────► Mega RX1
                                                         │
PC LPT outputs ── normally connected host path ───┬────► printer
                                                │        ▲
Mega data/control ── disabled output buffers ────┘        │
PC LPT status ◄── status routing ◄────────────────────────┘
                                     └──► buffered Mega inputs
```

The Mega sits on a parallel branch. Normal print jobs travel directly through the host path without firmware intervention. A plain Y cable supports high-impedance monitoring only. A frozen PC can hold every output driven indefinitely. **Automatic printing requires a way to disconnect those outputs physically** or a verified external host tri-state grant. Bus silence cannot establish ownership.

For this build, connect only the serial receiver and power. Leave printer wiring off the development board. Use an independent supply for the watchdog and ensure the printer and interface have power during the intended failure. Avoid backfeeding an unpowered PC through serial, USB or LPT pins.

## Condition 1 • Appliance heartbeat

Proposed bench defaults for a 5 V Arduino Mega 2560. No appliance protocol was present on the starting branch.

* Feed RX1 (D19) through a receiver matched to the appliance. Use a MAX232-class converter for RS-232, or a compatible logic-level interface for TTL UART. Provide a signal reference or galvanic isolation and ensure idle high on disconnect. Leave TX1 (D18) open. The appliance must have a UART or suitable adapter.
* Send ASCII `HB\n` once per second at 9600 baud, 8N1, no flow control. CRLF also works. Generate this signal from the application path whose progress matters. A separate timer can keep running after the logger stalls.
* Reject malformed lines through the next LF. Complete each line in under 250 ms. Ignore repeats less than 500 ms after the last accepted frame. The simple token cannot distinguish replay or a repeating faulty sender.
* Set timing constants in `LastWill/Heartbeat.h`. The sketch uses unsigned elapsed time and services up to 32 received bytes per loop.

| State | Built-in LED | Transition |
| --- | --- | --- |
| Waiting | Off | First valid frame starts qualification. Silence at boot never arms the device. |
| Qualifying | Slow blink, 1 Hz | Three frames with gaps from 500 to 1999 ms establish health. A 2 s gap resets qualification. |
| Healthy | Solid | Each accepted frame refreshes the deadline. At 5 s without one, enter Lost. |
| Lost | Fast blink, 4 Hz | Keep the alarm active until three qualifying frames reestablish health. |

Only Lost satisfies condition 1. Reset returns to Waiting. A watchdog reboot during an outage therefore loses prior qualification. Decide whether to persist arming before deployment.

## Proposed printer interface for a later build

Assume a PC DB-25 in forward-only SPP/Centronics compatibility mode. Confirm the printer manual, connector, voltage levels, cable length and timing before selecting parts. The following are physical pin levels. A slash denotes active low.

| PC DB-25 | Signal | Interface requirement |
| --- | --- | --- |
| 2–9 | D0–D7 | Switch all eight host outputs. Provide a separate tri-state driver for the Mega. |
| 1, 14, 16, 17 | /STROBE, /AUTOFEED, /INIT, /SELECTIN | Switch all four. Hold /STROBE and /INIT high through handover. |
| 10–13, 15 | /ACK, BUSY, PAPER END, SELECT, /ERROR | Sense through high-impedance receivers. During takeover isolate PC status and present BUSY high and /ACK high to the PC. |
| 18–25 | Returns | Maintain appropriate signal returns. Verify isolation and grounding before connecting stations. |

Use a hardware interlock with a normally closed host path, break-before-make switching and external defaults that disable the Mega drivers during boot, reset and brownout. Require actual host isolation feedback for grant. Gate driver enable with grant, power-good and drive request in hardware. Inhibit reconnect until the drivers are off. Use powered-off tolerant buffers and defined idle levels during the break. Confirm reset sequencing on the bench. The table is a functional specification, not a construction schematic.

### Target print sequence for hardware

1. Require Lost, the remaining operator-defined conditions, arming and no previous attempt for this incident. Inhibit during maintenance. Until policy is defined, authorization stays false.
2. Check for a quiet host and inactive strobe. Block new PC transfers, let any in-flight handshake finish, then isolate host outputs. Abort on activity, stuck strobe, missing grant or deadline expiry. Recheck heartbeat and policy before committing. Cancel if valid heartbeats resume before the first byte.
3. With drivers disabled, preload idle controls and the first byte. Require grant and printer ready (SELECT high, /ERROR high, PAPER END low, BUSY low, /ACK high). Preserve existing printer state. Never pulse /INIT. A partial host job may leave the printer inside a control sequence. Validate the message boundary on the actual printer.
4. Persist an attempt marker before the first strobe. For each byte, meet data setup, pulse /STROBE low, hold data, then verify the printer-specific handshake with edge capture and a bounded deadline. Continue monitoring serial. After the first strobe finish the record on heartbeat recovery if ownership and printer health persist.
5. On completion or fault, idle controls, disable drivers, verify release and restore the PC path at a safe boundary. Grant loss disables outputs immediately. Latch uncertain delivery after a timeout or interrupted attempt. Avoid automatic retransmission until an operator clears the incident. An ACK confirms interface acceptance only.

## Verification

Open `LastWill/LastWill.ino` in Arduino IDE and select Arduino Mega or Mega 2560, ATmega2560. No additional libraries are needed. Run the portable tests from the repository root with

```sh
g++ -std=c++11 -Wall -Wextra -Werror firmware/tests/heartbeat.cpp -o /tmp/test-heartbeat
/tmp/test-heartbeat
```

For a serial bench check, start with no sender, send three one-second frames, unplug TX for five seconds, then resume for three frames. Expect off, slow blink, solid, fast blink and solid in that order. Repeat with garbage lines and a reset during silence.

Before enabling printing, scope both driver enables, /STROBE and /INIT during normal printing, a PC frozen with outputs asserted, reset and power loss. Require zero overlap and no unintended pulses. Test active jobs, missing ACK, paper out, recovery during transfer and reboot after a partial message. Verify the paper record and normal PC printing after handback.

Remaining decisions include the actual board and electrical interfaces, heartbeat contract, failure and maintenance policy, Last Will text and encoding, time source if needed, rearming rules and printer-specific handshake limits.

### Cloud build and simulation

Run from the repository root on Linux with Bash, host GCC/G++ and UBSan, Arduino AVR GCC 7.3.0 on PATH, Arduino AVR Boards 1.8.8 extracted locally, and libsimavr-dev 1.6 installed.

```sh
AVR_CORE=/absolute/path/to/avr firmware/tests/check.sh /tmp/lastwill-build
```

The script compiles this self-contained sketch directly with the Mega variant and Arduino core. It compares the application HEX bytes with the linked ELF, then runs the ELF on a 16 MHz simulated ATmega2560. The harness injects bytes at the USART1 peripheral and samples PB7 (D13). This bypasses the physical serial link. The HEX excludes the bootloader. A second build runs the virtual parallel printer tests described in [SIMULATION.md](SIMULATION.md).
