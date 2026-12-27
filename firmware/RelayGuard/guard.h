#pragma once
#include <stdint.h>

// Logic common to the Nano fixture and the host contact model. Units: us.
// Stage bits are cumulative. Release data first and PC status last.
enum { BLOCK=1, CUT=2, BANK=4, WINDOW=8 };
typedef struct {
    uint32_t since, started;
    uint8_t outputs, returning, locked;
} Guard;

static inline uint8_t guard_step(Guard *g, uint32_t now, int request, int safe, int hostQuiet) {
    if (!g->outputs) {
        if (request && safe && hostQuiet && !g->locked) {
            g->since = g->started = now;
            g->outputs = BLOCK;
        }
        return g->outputs;
    }
    if (!g->returning && (!request || !safe || !hostQuiet || now-g->started >= 6000000UL)) {
        g->returning = g->locked = 1;
        g->outputs &= ~WINDOW;
        g->since = now;
    }
    if (now-g->since >= 30000UL) {
        g->since = now;
        if (!g->returning) {
            if (!(g->outputs & CUT)) g->outputs |= CUT;
            else if (!(g->outputs & BANK)) g->outputs |= BANK;
            else g->outputs |= WINDOW;
        } else if (g->outputs & BANK) g->outputs &= ~BANK;
        else if (g->outputs & CUT) {
            if (hostQuiet) g->outputs &= ~CUT;
        }
        else g->outputs = 0;
    }
    return g->outputs;
}
