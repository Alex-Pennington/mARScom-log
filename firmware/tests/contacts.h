#pragma once
#include "../RelayGuard/guard.h"
// Each changeover pole has an open interval and three target bounces.
// All times are measured from the last coil command, not a firmware delay.
typedef struct {
    uint8_t target, from;
    uint32_t at;
} Contact;
enum { PC, OPEN, UNO };
static inline int position(Contact *p, unsigned i, unsigned now, int on, unsigned skew) {
    int goal = on ? UNO : PC;
    if (goal != p->target) {
        p->from = p->target;
        p->target = goal;
        p->at = now;
    }
    if (p->from == goal) return goal;
    unsigned age = now-p->at;
    unsigned start = 2000 + (i*773 + skew*137 + (on ? 0 : 4100)) % 13000;
    if (age < start) return p->from;
    age -= start;
    if (age < 500 || (age < 3500 && ((age-500)/500)%2)) return OPEN;
    return goal;
}
static inline unsigned group(unsigned i) {
    return i<10 ? BANK : i<12 ? CUT : BLOCK;
}
