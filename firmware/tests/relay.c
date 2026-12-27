// Reuse the exact UART, reset and GPIO fixture for the Uno.
#include "avr_fixture.h"
#include "contacts.h"

enum test_case { PRINT, CANCEL, COLLIDE, BLACKOUT, TIMEOUT, STUCK, SKEW };
static void relay_test(enum test_case which, const char *path) {
    const char expected[] = "\r\nmARScom-log LAST WILL - APPLIANCE HEARTBEAT LOST\r\n";
    Guard g = {0};
    Contact contacts[14] = {0};
    int pos[14], previous = 1, count = 0, seen = 0, power = 1, quiet = 1, blocked = 0;
    unsigned req = 0, edge = 0, traces = 0;
    FILE *log = NULL;
    if (which == PRINT) {
        log = fopen(path,"w");
        assert(log);
        fputs("elapsed_us,K7,K6,K1_to_K5,window,bytes\n",log);
    }
    input('K',1,1);
    input('K',2,1);
    for (unsigned t = 0; t < 500000; t += 4) {
        if (power) run(4);
        int c = power ? read_port('C').port : 4;
        if ((c & 1) && !seen) { seen = 1; req = t; }
        if (seen && t-req == 40000) {
            if (which == CANCEL) for (char *s="HB\n"; *s; ++s) avr_raise_irq(rx,*s);
            if (which == COLLIDE) quiet = 0;
        }
        if (which == COLLIDE && seen && t-req == 144000) quiet = 1;
        if (which == BLACKOUT && count == 3 && t-edge >= 40) power = 0;
        unsigned out = power ? guard_step(&g,t,c & 1,quiet,quiet) : 0;
        if (out != traces && log) {
            fprintf(log,"%u,%d,%d,%d,%d,%d\n",t-req,!!(out&BLOCK),!!(out&CUT),
                    !!(out&BANK),!!(out&WINDOW),count);
        }
        traces = out;
        input('K',0,out & WINDOW);
        input('K',1,quiet && !g.locked);
        for (unsigned i=0;i<14;i++)
            pos[i] = position(contacts+i,i,t,out & group(i),which == SKEW ? 71 : 0);
        if (which == STUCK) pos[3] = PC; // D3 is low on frozen PC 0xA5, high on CR.
        if (power && (out & BANK)) {
            for (int i=10;i<14;i++) assert(pos[i] == UNO);
        }
        if ((out & WINDOW) && which != STUCK)
            for (int i=0;i<14;i++) assert(pos[i] == UNO);
        // /STROBE and /INIT are pulled high in the open state. Idle PC.
        int enabled = (out & WINDOW) && (c & 2) && power;
        int strobe = pos[10] != UNO || !enabled || (c & 4);
        if (!strobe) {
            avr_ioport_state_t data = read_port('A');
            assert(data.ddr == 255);
            unsigned bus = 0;
            for (int i=0;i<8;i++) {
                int bit = pos[i] == UNO ? (data.port>>i)&1 : pos[i] == PC ? (0xa5>>i)&1 : 1;
                bus |= bit<<i;
            }
            if (bus != data.port) { blocked = 1; strobe = 1; }
            if (previous && !strobe) {
                assert(pos[12] == UNO && pos[13] == UNO);
                assert(count < (int)sizeof(expected)-1 && bus == (unsigned)expected[count]);
                count++;
                edge = t;
                input('K',3,1);
            }
        }
        previous = strobe;
        if (count && t-edge == 40 && which != TIMEOUT) input('E',4,0);
        if (count && t-edge == 80) { input('E',4,1); input('K',3,0); }
    }
    if (log) fclose(log);
    assert(seen && !traces && blocked == (which == STUCK));
    for (int i=0;i<14;i++) assert(pos[i] == PC);
    assert(count == (which == PRINT || which == SKEW ? 52 :
                     which == BLACKOUT ? 3 : which == TIMEOUT ? 1 : 0));
    const char *labels[]={"normal","heartbeat during transfer","host activity latched",
        "power loss after byte 3","missing ACK","stuck data pole inhibited","alternate contact skew"};
    printf("PASS relay %-28s strobes=%d final=NC\n",labels[which],count);
}
int main(int argc, char **argv) {
    setbuf(stdout,NULL);
    elf_firmware_t image = {0};
    if (argc != 3 || elf_read_firmware(argv[1],&image)) return 1;
    cpu = avr_make_mcu_by_name("atmega328p");
    if (!cpu || avr_init(cpu)) return 1;
    cpu->frequency = 16000000;
    avr_load_firmware(cpu,&image);
    rx = avr_io_getirq(cpu,AVR_IOCTL_UART_GETIRQ('0'),UART_IRQ_INPUT);
    arm();
    for (int i=0;i<=SKEW;i++) {
        pid_t pid=fork();
        if (pid < 0) return 1;
        if (!pid) { relay_test(i,argv[2]); _exit(0); }
        int s;
        if (waitpid(pid,&s,0) != pid || s) return 1;
    }
}
