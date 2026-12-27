#include <Arduino.h>
#include "Heartbeat.h"
#ifdef LASTWILL_SIM
#include "Takeover.h"
#endif

Heartbeat appliance;

void setup() {
  // Mega 2560 RX1 on D19. Leave TX1 disconnected.
  Serial1.begin(9600);
  pinMode(LED_BUILTIN, OUTPUT);
#ifdef LASTWILL_SIM
  printer.begin();
#endif
}

void loop() {
  for (uint8_t i = 0; i < 32 && Serial1.available(); ++i) {
    appliance.receive(Serial1.read(), millis());
  }
  const uint32_t now = millis();
  appliance.tick(now);
#ifdef LASTWILL_SIM
  printer.poll(appliance.missing());
#endif
  const Heartbeat::State state = appliance.state();
  const bool blink = state == Heartbeat::Qualifying || state == Heartbeat::Lost;
  const uint16_t halfPeriod = state == Heartbeat::Lost ? 125 : 500;
  digitalWrite(LED_BUILTIN, state == Heartbeat::Healthy ||
               (blink && (now / halfPeriod) % 2));
}
