#include <assert.h>
#include <stdio.h>
#include "contacts.h"

int main(void) {
    // Check the full transfer and reverse sequence across delay permutations,
    // including a micros() wrap. All runs assume idle PC control lines.
    for (unsigned seed=0;seed<512;seed++) {
        Guard g={0};
        Contact p[14]={0};
        int pos[14];
        unsigned windows=0;
        for (unsigned t=0;t<=250000;t+=100) {
            unsigned out=guard_step(&g,UINT32_MAX-70000+t,t<120000,1,1);
            for (int i=0;i<14;i++) pos[i]=position(p+i,i,t,out&group(i),seed);
            if (out&WINDOW) {
                windows++;
                for (int i=0;i<14;i++) assert(pos[i]==UNO);
            }
            if (pos[10]==PC)
                for (int i=0;i<10;i++) assert(pos[i]==PC);
            if (pos[10]!=PC) assert(pos[12]==UNO && pos[13]==UNO);
        }
        assert(windows==300 && !g.outputs && g.locked);
        for (int i=0;i<14;i++) assert(pos[i]==PC);
    }
    puts("PASS 512 skew sweeps including timer wrap and reverse order");
    Guard g={0};
    for (unsigned t=0;t<=6200000;t+=1000) {
        unsigned out=guard_step(&g,t,1,1,1);
        if (t==5999000) assert(out&WINDOW);
        if (t>=6000000) assert(!(out&WINDOW));
    }
    assert(!g.outputs && g.locked);
    puts("PASS stuck request cut off at 6 seconds");
    g=(Guard){0};
    for (unsigned t=0;t<=500000;t+=1000) {
        unsigned out=guard_step(&g,t,1,1,t<110000 || t>=350000);
        if (t>=110000 && t<350000) assert((out&CUT) && !(out&WINDOW));
    }
    assert(!g.outputs);
    puts("PASS powered return waits for quiet host controls");

    // Negative control: total rail collapse bypasses the sequencer.
    // An NC contact repeatedly connecting a low PC strobe can clock bytes.
    Contact k6={UNO,UNO,0};
    unsigned edges=0;
    int high=1;
    for (unsigned t=0;t<30000;t+=100) {
        int next=position(&k6,10,t,0,0)!=PC;
        if (high && !next) edges++;
        high=next;
    }
    assert(edges>0);
    printf("HAZARD blackout with PC /STROBE low: %u falling edges in model\n",edges);
}
