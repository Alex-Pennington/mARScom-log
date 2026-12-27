#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=${1:-/tmp/lastwill-uno}
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
core=${AVR_CORE:?Set AVR_CORE to the Arduino AVR platform directory}/cores/arduino
flags=(-mmcu=atmega328p -DF_CPU=16000000UL -DARDUINO=10819 -DARDUINO_ARCH_AVR
       -DARDUINO_AVR_UNO -Os -flto -ffunction-sections -fdata-sections
       -I"$core" -I"$AVR_CORE/variants/standard")
avr-g++ --version | head -1
grep '^version=' "$AVR_CORE/platform.txt"
for file in "$core"/*.{c,S}; do
    avr-gcc "${flags[@]}" -c "$file" -o "$work/${file##*/}.o"
done
for file in "$core"/*.cpp LastWill/LastWill.ino; do
    avr-g++ "${flags[@]}" -std=gnu++11 -fno-exceptions -fno-threadsafe-statics -x c++ -c "$file" -o "$work/${file##*/}.o"
done
avr-g++ -mmcu=atmega328p -Os -flto -Wl,--gc-sections "$work"/*.o -o "$out/UnoMonitor.elf"
avr-size "$out/UnoMonitor.elf"
avr-objcopy -O ihex -R .eeprom "$out/UnoMonitor.elf" "$out/UnoMonitor.hex"
avr-objcopy -O binary -R .eeprom "$out/UnoMonitor.elf" "$work/elf.bin"
avr-objcopy -I ihex -O binary "$out/UnoMonitor.hex" "$work/hex.bin"
cmp "$work/elf.bin" "$work/hex.bin"
echo "PASS HEX matches ELF application bytes"

# Keep the active GPIO model out of the deployable HEX.
avr-g++ "${flags[@]}" -DLASTWILL_SIM -std=gnu++11 -fno-exceptions -fno-threadsafe-statics -x c++ -c LastWill/LastWill.ino -o "$work/LastWill.ino.o"
avr-g++ -mmcu=atmega328p -Os -flto -Wl,--gc-sections "$work"/*.o -o "$work/simulation.elf"
gcc -DUNO_MODEL -Wall -Wextra -Werror -I"${SIMAVR_INCLUDE:-/usr/include/simavr}" tests/printer.c -lsimavr -o "$work/printer"
"$work/printer" "$work/simulation.elf" "$out/printed.txt"

# Relay option: real Uno AVR and shared host-side Nano sequencing logic.
gcc -DUNO_MODEL -Wall -Wextra -Werror -I"${SIMAVR_INCLUDE:-/usr/include/simavr}" tests/relay.c -lsimavr -o "$work/relay"
"$work/relay" "$work/simulation.elf" "$out/relay.csv"
avr-g++ "${flags[@]}" -DRELAY_FIXTURE -include Arduino.h -std=gnu++11 -fno-exceptions -fno-threadsafe-statics -x c++ -c RelayGuard/RelayGuard.ino -o "$work/LastWill.ino.o"
avr-g++ -mmcu=atmega328p -Os -flto -Wl,--gc-sections "$work"/*.o -o "$work/guard.elf"
avr-size "$work/guard.elf"
gcc -Wall -Wextra -Werror tests/relay_faults.c -o "$work/faults"
"$work/faults"
