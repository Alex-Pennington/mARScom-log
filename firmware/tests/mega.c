// Exercise the linked firmware via simulated Mega USART1 and D13 (PB7).
#include <assert.h>
#include <stdio.h>
#include <sim_avr.h>
#include <sim_elf.h>
#include <avr_ioport.h>
#include <avr_uart.h>

static avr_t *chip;
static avr_irq_t *rx;

static void until_ms(unsigned ms) {
    while (chip->cycle < (uint64_t)ms * 16000) {
        int state = avr_run(chip);
        assert(state != cpu_Crashed && state != cpu_Done);
    }
}

static void send_line(unsigned ms, const char *s) {
    for (; *s; ++s, ms += 2) {
        until_ms(ms);
        avr_raise_irq(rx, *s);
    }
}

static void led(unsigned ms, int expected) {
    until_ms(ms);
    avr_ioport_state_t b = {0};
    int rc = avr_ioctl(chip, AVR_IOCTL_IOPORT_GETSTATE('B'), &b);
    assert(rc == 0 && b.ddr == 0x80);
    int actual = !!(b.pin & 0x80);
    printf("%5u ms  D13=%d  expected=%d\n", ms, actual, expected);
    assert(actual == expected);
}

int main(int argc, char **argv) {
    elf_firmware_t image = {0};
    if (argc != 2 || elf_read_firmware(argv[1], &image)) return 1;
    chip = avr_make_mcu_by_name("atmega2560");
    if (!chip || avr_init(chip)) return 1;
    chip->frequency = 16000000;
    avr_load_firmware(chip, &image);
    rx = avr_io_getirq(chip, AVR_IOCTL_UART_GETIRQ('1'), UART_IRQ_INPUT);
    assert(rx);
    led(600, 0);
    send_line(1000, "HB\n");
    led(1600, 1);
    send_line(2000, "HB\r\n");
    led(2200, 0);
    send_line(3000, "HB\n");
    led(3200, 1);
    send_line(6000, "xHB\n");
    led(7970, 1);
    led(8050, 0);
    led(8180, 1);
    led(8300, 0);
    send_line(9000, "HB\n");
    send_line(10000, "HB\n");
    led(10050, 0);
    send_line(11000, "HB\n");
    led(11050, 1);
    led(11300, 1);
    avr_terminate(chip);
    puts("PASS Mega boot, qualification, loss and recovery");
}
