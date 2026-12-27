#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=${1:-/tmp/lastwill-build}
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
g++ -std=c++11 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all tests/heartbeat.cpp -o "$work/unit"
"$work/unit"
echo "PASS heartbeat unit tests with UBSan"
core=${AVR_CORE:?Set AVR_CORE to the Arduino AVR platform directory}/cores/arduino
flags=(-mmcu=atmega2560 -DF_CPU=16000000UL -DARDUINO=10819 -DARDUINO_ARCH_AVR
       -DARDUINO_AVR_MEGA2560 -Os -flto -ffunction-sections -fdata-sections
       -I"$core" -I"$AVR_CORE/variants/mega")
avr-g++ --version | head -1
grep '^version=' "$AVR_CORE/platform.txt"
for file in "$core"/*.{c,S}; do
    avr-gcc "${flags[@]}" -c "$file" -o "$work/${file##*/}.o"
done
for file in "$core"/*.cpp LastWill/LastWill.ino; do
    avr-g++ "${flags[@]}" -std=gnu++11 -fno-exceptions -fno-threadsafe-statics -x c++ -c "$file" -o "$work/${file##*/}.o"
done
avr-g++ -mmcu=atmega2560 -Os -flto -Wl,--gc-sections "$work"/*.o -o "$out/LastWill.elf"
avr-size "$out/LastWill.elf"
avr-objcopy -O ihex -R .eeprom "$out/LastWill.elf" "$out/LastWill.hex"
avr-objcopy -O binary -R .eeprom "$out/LastWill.elf" "$work/elf.bin"
avr-objcopy -I ihex -O binary "$out/LastWill.hex" "$work/hex.bin"
cmp "$work/elf.bin" "$work/hex.bin"
echo "PASS HEX matches ELF application bytes"
gcc -Wall -Wextra -Werror -I"${SIMAVR_INCLUDE:-/usr/include/simavr}" tests/mega.c -lsimavr -o "$work/mega"
"$work/mega" "$out/LastWill.elf"

# Keep the active GPIO model out of the deployable HEX.
avr-g++ "${flags[@]}" -DLASTWILL_SIM -std=gnu++11 -fno-exceptions -fno-threadsafe-statics -x c++ -c LastWill/LastWill.ino -o "$work/LastWill.ino.o"
avr-g++ -mmcu=atmega2560 -Os -flto -Wl,--gc-sections "$work"/*.o -o "$work/simulation.elf"
gcc -Wall -Wextra -Werror -I"${SIMAVR_INCLUDE:-/usr/include/simavr}" tests/printer.c -lsimavr -o "$work/printer"
"$work/printer" "$work/simulation.elf" "$out/printed.txt"
