#pragma once
// Simulation wiring only. External interlock owns host isolation and output gating.
#include <avr/eeprom.h>

static volatile bool ackEdge;
static void acknowledge() { ackEdge = true; }

class Takeover {
  enum Phase { Idle, Quiet, Request, Prepare, Setup, Ack, Release, Locked };
  enum { Grant=1, Safe=2, Permit=4, Busy=8, Paper=16, Online=32, NoError=64 };
  enum { Req=1, Drive=2, StrobeHigh=4 };
  Phase phase = Idle;
  uint32_t since = 0;
  uint8_t index = 0;
  bool attempted = false;
  static constexpr uint8_t ackPin = 2;
  static uint8_t *marker() { return reinterpret_cast<uint8_t *>(0); }

  void enter(Phase next) {
    since = micros();
    phase = next;
  }
  void release() {
    PORTC = Req | StrobeHigh;
    DDRA = 0;
    PORTA = 0;
    enter(Release);
  }
  bool ready(uint8_t s) const {
    return (s & (Online | NoError | Busy | Paper)) == (Online | NoError)
           && digitalRead(ackPin);
  }
public:
  void begin() {
    PORTC = StrobeHigh;
    DDRC = Req | Drive | StrobeHigh;
    attachInterrupt(digitalPinToInterrupt(ackPin), acknowledge, FALLING);
    if (eeprom_read_byte(marker()) != 0xff) phase = Locked;
  }

  void poll(bool missing) {
    static const char line[] = "\r\nmARScom-log LAST WILL - APPLIANCE HEARTBEAT LOST\r\n";
    const uint32_t elapsed = micros() - since;
    const uint8_t s = PINK;
    const bool allowed = (s & (Safe | Permit)) == (Safe | Permit);
    if (phase == Locked) return;
    if (phase == Release) {
      if (elapsed >= 100) {
        PORTC = StrobeHigh;
        enter(Locked);  // one request per boot, including aborted attempts
      }
      return;
    }
    if (phase == Idle || phase == Quiet) {
      if (!missing || !allowed || (s & Grant) || !ready(s)) phase = Idle;
      else if (phase == Idle) enter(Quiet);
      else if (elapsed >= 100000) {
        PORTC = Req | StrobeHigh;
        enter(Request);
      }
      return;
    }
    if (!allowed || (!index && !missing) || (phase != Request && !(s & Grant))) {
      release();
      return;
    }
    switch (phase) {
      case Request:
        if (elapsed >= 250000) release();
        else if ((s & Grant) && ready(s)) enter(Prepare);
        break;
      case Prepare:
        if (!ready(s)) { release(); break; }
        if (!attempted) {
          attempted = true;
          eeprom_update_byte(marker(), 0);
          break;
        }
        if (!eeprom_is_ready()) break;
        if (eeprom_read_byte(marker()) != 0) { release(); break; }
        PORTA = line[index];
        DDRA = 0xff;
        PORTC = Req | Drive | StrobeHigh;
        enter(Setup);
        break;
      case Setup:
        if (!ready(s)) { release(); break; }
        if (elapsed >= 20) {
          ackEdge = false;
          PORTC = Req | Drive;
          delayMicroseconds(10);
          PORTC = Req | Drive | StrobeHigh;
          ++index;
          enter(Ack);
        }
        break;
      case Ack:
        if (elapsed >= 100000 || (s & Paper) || !(s & Online) || !(s & NoError))
          release();
        else if (elapsed >= 20 && ackEdge && ready(s)) {
          if (!line[index]) release();
          else {
            PORTA = line[index];
            enter(Setup);
          }
        }
        break;
      default: break;
    }
  }
};
static Takeover printer;
