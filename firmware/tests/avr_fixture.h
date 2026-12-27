#pragma once
// Fork a common AVR snapshot just before heartbeat expiry.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
#include <sim_avr.h>
#include <sim_elf.h>
#include <avr_ioport.h>
#include <avr_uart.h>
#include <avr_eeprom.h>

static avr_t *cpu;
static avr_irq_t *rx;
static void run(unsigned us) {
    uint64_t end = cpu->cycle + 16ULL * us;
    while (cpu->cycle < end) {
        int st = avr_run(cpu);
        assert(st != cpu_Crashed && st != cpu_Done);
    }
}
static void input(char port, int bit, int value) {
#ifdef UNO_MODEL
    static int safe, permit;
    if (port == 'E') { port = 'D'; bit = 2; }
    else {
        assert(port == 'K');
        port = 'C';
        if (bit == 1 || bit == 2) {
            if (bit == 1) safe = value;
            else permit = value;
            bit = 1;
            value = safe && permit;
        } else if (bit > 2) --bit;
    }
#endif
    avr_raise_irq(avr_io_getirq(cpu, AVR_IOCTL_IOPORT_GETIRQ(port), bit), !!value);
}
static avr_ioport_state_t physical(char port) {
    avr_ioport_state_t p = {0};
    int rc = avr_ioctl(cpu, AVR_IOCTL_IOPORT_GETSTATE(port), &p);
    assert(rc == 0);
    return p;
}
static avr_ioport_state_t read_port(char port) {
#ifdef UNO_MODEL
    avr_ioport_state_t d = physical('D'), b = physical('B'), p = {0};
    if (port == 'C') p.port = (d.port >> 3) & 7;
    else {
        assert(port == 'A');
        p.port = (d.port >> 6) | (b.port << 2);
        p.ddr = (d.ddr >> 6) | (b.ddr << 2);
    }
    return p;
#else
    return physical(port);
#endif
}
static void beat(void) {
    for (char *p = "HB\n"; *p; p++) {
        avr_raise_irq(rx, *p);
        run(2000);
    }
}
static void arm(void) {
    run(10000);
    input('E',4,1);
    input('K',5,1);
    input('K',6,1);
    beat(); run(994000); beat(); run(994000); beat();
    run(4950000);
    assert(read_port('C').port == 4 && !read_port('A').ddr);
}
