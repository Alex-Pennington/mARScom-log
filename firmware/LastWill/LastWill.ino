#include <Arduino.h>
#include "Heartbeat.h"
#ifdef LASTWILL_SIM
#include "Takeover.h"
#endif

#if defined(__AVR_ATmega328P__)
#define HEARTBEAT_PORT Serial
#else
#define HEARTBEAT_PORT Serial1
#endif
Heartbeat appliance;

void setup() {
  // Uno uses isolated USB serial. Mega uses RX1 on D19.
  HEARTBEAT_PORT.begin(9600);
#if !defined(LASTWILL_SIM) || !defined(__AVR_ATmega328P__)
  pinMode(LED_BUILTIN, OUTPUT);
#endif
#ifdef LASTWILL_SIM
  printer.begin();
#endif
}

void loop() {
  for (uint8_t i = 0; i < 32 && HEARTBEAT_PORT.available(); ++i) {
    appliance.receive(HEARTBEAT_PORT.read(), millis());
  }
  const uint32_t now = millis();
  appliance.tick(now);
#ifdef LASTWILL_SIM
  printer.poll(appliance.missing());
#endif
#if !defined(LASTWILL_SIM) || !defined(__AVR_ATmega328P__)
  const Heartbeat::State state = appliance.state();
  const bool blink = state == Heartbeat::Qualifying || state == Heartbeat::Lost;
  const uint16_t halfPeriod = state == Heartbeat::Lost ? 125 : 500;
  digitalWrite(LED_BUILTIN, state == Heartbeat::Healthy ||
               (blink && (now / halfPeriod) % 2));
#endif
}
