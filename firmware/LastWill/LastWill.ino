#include <Arduino.h>
#include "Heartbeat.h"

Heartbeat appliance;

void setup() {
  // Mega 2560 RX1 on D19. Leave TX1 disconnected.
  Serial1.begin(9600);
  pinMode(LED_BUILTIN, OUTPUT);
  // No printer outputs or takeover requests in this monitor build.
}

void loop() {
  for (uint8_t i = 0; i < 32 && Serial1.available(); ++i) {
    appliance.receive(Serial1.read(), millis());
  }
  const uint32_t now = millis();
  appliance.tick(now);
  const Heartbeat::State state = appliance.state();
  const bool blink = state == Heartbeat::Qualifying || state == Heartbeat::Lost;
  const uint16_t halfPeriod = state == Heartbeat::Lost ? 125 : 500;
  digitalWrite(LED_BUILTIN, state == Heartbeat::Healthy ||
               (blink && (now / halfPeriod) % 2));
}
