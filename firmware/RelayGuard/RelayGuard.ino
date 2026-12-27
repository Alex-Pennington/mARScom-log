// Bench sequencer for the relay model. Coil operation excluded by default.
#include "guard.h"
Guard guard = {};
volatile bool activity = true;
void markActivity() { activity = true; }
uint32_t lastActivity;

void setup() {
  attachInterrupt(digitalPinToInterrupt(2), markActivity, FALLING);
  attachInterrupt(digitalPinToInterrupt(3), markActivity, FALLING);
#ifdef RELAY_FIXTURE
  PORTB = 0;
  DDRB = 0x1f; // D8..12. External pulldowns keep coils and grants off at reset.
#endif
}

void loop() {
  noInterrupts();
  bool event = activity;
  activity = false;
  interrupts();
  const uint32_t now = micros();
  const uint8_t p = PIND;
  if (event || (p & 0x0c) != 0x0c) lastActivity = now;
  const bool quiet = now-lastActivity >= 100000UL;
  // Printer ACK and BUSY may toggle during our own transmission.
  const bool idle = (p & 0xc0) == 0x40;
  const bool safe = quiet && (p & 0x20) && ((guard.outputs & WINDOW) || idle);
  const uint8_t out = guard_step(&guard, now, p & 0x10, safe, quiet);
#ifdef RELAY_FIXTURE
  PORTB = out | ((safe && !guard.locked) ? 0x10 : 0);
#else
  (void)out;
#endif
}
