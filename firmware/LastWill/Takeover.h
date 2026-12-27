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

#if defined(__AVR_ATmega328P__)
  // D3..5 controls, D6..13 data. D13 LED is unavailable during simulation.
  static void control(uint8_t v) { PORTD = (PORTD & ~0x38) | (v << 3); }
  static void initControl() { control(StrobeHigh); DDRD |= 0x38; }
  static void data(uint8_t v) {
    PORTD = (PORTD & 0x3f) | (v << 6);
    PORTB = v >> 2;
    DDRD |= 0xc0;
    DDRB |= 0x3f;
  }
  static void floatData() {
    DDRD &= 0x3f;
    DDRB &= 0xc0;
    PORTD &= 0x3f;
    PORTB = 0;
  }
  static uint8_t status() {
    const uint8_t v = PINC;
    // External interlock combines SAFE and PERMIT on A1.
    return (v & 1) | ((v & 2) ? Safe | Permit : 0) | ((v & 0x3c) << 1);
  }
#else
  static void control(uint8_t v) { PORTC = v; }
  static void initControl() { control(StrobeHigh); DDRC = Req | Drive | StrobeHigh; }
  static void data(uint8_t v) { PORTA = v; DDRA = 0xff; }
  static void floatData() { DDRA = 0; PORTA = 0; }
  static uint8_t status() { return PINK; }
#endif

  void enter(Phase next) {
    since = micros();
    phase = next;
  }
  void release() {
    control(Req | StrobeHigh);
    floatData();
    enter(Release);
  }
  bool ready(uint8_t s) const {
    return (s & (Online | NoError | Busy | Paper)) == (Online | NoError)
           && digitalRead(ackPin);
  }
public:
  void begin() {
    initControl();
    attachInterrupt(digitalPinToInterrupt(ackPin), acknowledge, FALLING);
    if (eeprom_read_byte(marker()) != 0xff) phase = Locked;
  }

  void poll(bool missing) {
    static const char line[] = "\r\nmARScom-log LAST WILL - APPLIANCE HEARTBEAT LOST\r\n";
    const uint32_t elapsed = micros() - since;
    const uint8_t s = status();
    const bool allowed = (s & (Safe | Permit)) == (Safe | Permit);
    if (phase == Locked) return;
    if (phase == Release) {
      if (elapsed >= 100) {
        control(StrobeHigh);
        enter(Locked);  // one request per boot, including aborted attempts
      }
      return;
    }
    if (phase == Idle || phase == Quiet) {
      if (!missing || !allowed || (s & Grant) || !ready(s)) phase = Idle;
      else if (phase == Idle) enter(Quiet);
      else if (elapsed >= 100000) {
        control(Req | StrobeHigh);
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
        data(line[index]);
        control(Req | Drive | StrobeHigh);
        enter(Setup);
        break;
      case Setup:
        if (!ready(s)) { release(); break; }
        if (elapsed >= 20) {
          ackEdge = false;
          control(Req | Drive);
          delayMicroseconds(10);
          control(Req | Drive | StrobeHigh);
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
            data(line[index]);
            enter(Setup);
          }
        }
        break;
      default: break;
    }
  }
};
static Takeover printer;
