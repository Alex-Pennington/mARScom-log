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
enum scenario { NORMAL, INHIBIT, ACTIVE, DENIED, RECOVER, NOACK, DROP, PAPER, REBOOT, BUSY, OFFLINE, FAULT, STUCK_ACK, MID };
static const char *names[] = {"complete line","no authorization","active host","grant timeout",
    "recovery before grant","missing ACK","grant revoked","paper out","prior attempt","printer busy","printer offline","printer error","ACK stuck low","recovery during print"};

static void test(enum scenario mode, const char *path) {
    const char expected[] = "\r\nmARScom-log LAST WILL - APPLIANCE HEARTBEAT LOST\r\n";
    char bytes[100] = {0};
    int count = 0, requests = 0, enabled = 0, granted = 0, previous = 4;
    uint64_t request_cycle = 0, edge_cycle = 0;
    unsigned request_at = 0, edge = 0, off = 0, changed = 0;
    int data = -1;
    input('K',1,mode != ACTIVE);
    input('K',2,mode != INHIBIT);
    input('K',4,mode == PAPER);
    input('K',3,mode == BUSY);
    input('K',5,mode != OFFLINE);
    input('K',6,mode != FAULT);
    input('E',4,mode != STUCK_ACK);
    int host_connected = 1, host_blocked = 0;
    unsigned restore_at = 0;
    for (unsigned t = 0; t < 500000; t += 4) {
        run(4);
        int control = read_port('C').port;
        avr_ioport_state_t a = read_port('A');
        if ((control & 1) && !(previous & 1)) {
            assert(++requests == 1 && t >= 100000);
            host_blocked = 1;
            request_at = t;
            request_cycle = cpu->cycle;
            if (mode == RECOVER) beat();
        }
        // Independent break-before-make model, with a frozen PC still driving.
        if ((control & 1) && t-request_at >= 500 && mode != DENIED)
            host_connected = 0;
        if (restore_at && t >= restore_at) {
            assert(!granted && !(control & 3) && (control & 4));
            host_connected = 1;
            host_blocked = 0;
            restore_at = 0;
        }
        if ((control & 1) && !granted && mode != DENIED && mode != RECOVER &&
            t - request_at >= 1000 && !(mode == DROP && count)) {
            assert(host_blocked && !host_connected);
            granted = 1;
            input('K',0,1);
        }
        if (control & 2) {
            assert(host_blocked && !host_connected);
            assert((control & 1) && a.ddr == 255);
            assert(granted || (mode == DROP && count && t-edge < 500));
            enabled = 1;
            if (data != (int)a.port) {
                assert(!count || t-edge >= 20);
                data = a.port;
                changed = t;
            }
        } else if (previous & 2) off = t;
        if (!(control & 4) && (previous & 4)) {
            assert(granted && (control & 2) && t-changed >= 16);
            assert(count < (int)sizeof(expected)-1 && data == expected[count]);
            bytes[count++] = data;
            edge = t;
            edge_cycle = cpu->cycle;
            input('K',3,1);
        }
        if (count && t-edge == 40) {
            if (mode == DROP) {
                granted = 0;
                input('K',0,0);
            }
            if (mode != NOACK) input('E',4,0); // D2 /ACK
        }
        if (count && t-edge == (mode == MID && count == 1 ? 6000u : 80u)) {
            input('E',4,1);
            input('K',3,0);
        }
        if (mode == MID && count == 1 && t-edge == 40) {
            // Queue a complete recovery frame while the printer is busy.
            for (char *p = "HB\n"; *p; p++) avr_raise_irq(rx, *p);
        }
        if (!(control & 1) && (previous & 1)) {
            assert(!(control & 2) && !a.ddr && (control & 4));
            assert(!enabled || (off && t-off >= 90));
            restore_at = t + 500;
            if (mode == DENIED) assert(cpu->cycle-request_cycle >= 250000ULL*16);
            if (mode == NOACK) assert(cpu->cycle-edge_cycle >= 100000ULL*16);
            granted = 0;
            input('K',0,0);
        }
        previous = control;
    }
    assert(host_connected && !host_blocked);
    assert(previous == 4 && !read_port('A').ddr && !granted);
    if (mode == NORMAL || mode == MID) {
        assert(!strcmp(bytes, expected));
        if (mode == NORMAL) {
            FILE *f = fopen(path, "wb");
            assert(f);
            fputs(bytes, f);
            assert(!fclose(f));
        }
    } else if (mode == NOACK || mode == DROP) assert(count == 1);
    else {
        assert(!enabled && !count);
        assert(requests == (mode == DENIED || mode == RECOVER));
    }
    if (count) {
        uint8_t marker = 255;
        avr_eeprom_desc_t desc = {.ee=&marker, .size=1};
        avr_ioctl(cpu, AVR_IOCTL_EEPROM_GET, &desc);
        assert(marker == 0);
    }
    printf("PASS %-24s requests=%d bytes=%d\n", names[mode], requests, count);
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

int main(int argc, char **argv) {
    setbuf(stdout,NULL);
    elf_firmware_t image = {0};
    if (argc != 3 || elf_read_firmware(argv[1], &image)) return 1;
#ifdef UNO_MODEL
    cpu = avr_make_mcu_by_name("atmega328p");
    const char uart = '0';
#else
    cpu = avr_make_mcu_by_name("atmega2560");
    const char uart = '1';
#endif
    if (!cpu || avr_init(cpu)) return 1;
    cpu->frequency = 16000000;
    avr_load_firmware(cpu, &image);
    rx = avr_io_getirq(cpu, AVR_IOCTL_UART_GETIRQ(uart), UART_IRQ_INPUT);
    assert(rx);
    arm();
    for (int i = 0; i <= MID; ++i) {
        if (i == REBOOT) continue;
        pid_t pid = fork();
        if (pid < 0) return 1;
        if (!pid) {
            test(i, argv[2]);
            if (i == NORMAL) {
                avr_reset(cpu);
                arm();
                test(REBOOT, argv[2]);
            }
            _exit(0);
        }
        int status;
        if (waitpid(pid,&status,0) != pid || status) {
            fprintf(stderr,"Failed scenario %s\n",names[i]);
            return 1;
        }
    }
    avr_terminate(cpu);
}
