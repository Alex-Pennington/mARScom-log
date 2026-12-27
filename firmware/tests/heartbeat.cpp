#include "../LastWill/Heartbeat.h"
#include <assert.h>

using H = Heartbeat;
void send(H &h, uint32_t now, const char *s = "HB\n") {
  while (*s) h.receive(*s++, now);
}

int main() {
  H h;
  h.tick(30000);
  send(h, 30000, "xxHB\nHBx\nHB\r\r\n\nH");
  send(h, 30250, "B\n");
  assert(h.state() == H::Waiting);
  send(h, 31000, "HB\nHB\nHB\n");
  assert(h.state() == H::Qualifying);
  h.tick(33000);
  assert(h.state() == H::Waiting);
  send(h, 34000);
  send(h, 35000, "HB\r\n");
  assert(h.state() == H::Qualifying);
  send(h, 36000);
  send(h, 39000, "junk\n");
  h.tick(40999);
  assert(h.state() == H::Healthy);
  h.tick(41000);
  assert(h.state() == H::Lost);
  send(h, 42000);
  send(h, 45000);
  send(h, 46000);
  assert(h.state() == H::Lost);
  send(h, 47000);
  assert(h.state() == H::Healthy);
  H wrap;
  send(wrap, UINT32_MAX - 2500);
  send(wrap, UINT32_MAX - 1500);
  send(wrap, UINT32_MAX - 500);
  wrap.tick(4498);
  assert(wrap.state() == H::Healthy);
  wrap.tick(4499);
  assert(wrap.state() == H::Lost);
}
