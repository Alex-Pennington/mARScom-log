#pragma once
#include <stdint.h>

class Heartbeat {
public:
  enum State { Waiting, Qualifying, Healthy, Lost };
  static constexpr uint32_t timeoutMs = 5000;
  static constexpr uint32_t qualifyGapMs = 2000;
  static constexpr uint32_t minSpacingMs = 500;
  static constexpr uint32_t frameMs = 250;
  static constexpr uint8_t required = 3;

  State state() const { return mode; }
  bool missing() const { return mode == Lost && count == 0; }

  void tick(uint32_t now) {
    if (pos && now - started >= frameMs) discard = true;
    if (mode == Healthy && now - last >= timeoutMs) {
      mode = Lost;
      count = 0;
    }
    if (count && now - last >= qualifyGapMs) {
      count = 0;
      if (mode == Qualifying) mode = Waiting;
    }
  }

  void receive(char c, uint32_t now) {
    tick(now);
    if (c == '\n') {
      if (!discard && (pos == 2 || pos == 3)) beat(now);
      pos = 0;
      discard = false;
      return;
    }
    if (discard) return;
    if (!pos) started = now;
    if (pos >= 3 || c != "HB\r"[pos]) discard = true;
    else ++pos;
  }

private:
  State mode = Waiting;
  uint32_t last = 0, started = 0;
  uint8_t count = 0, pos = 0;
  bool discard = false;

  void beat(uint32_t now) {
    if ((count || mode == Healthy) && now - last < minSpacingMs) return;
    last = now;
    if (mode == Healthy) return;
    if (mode == Waiting) mode = Qualifying;
    if (++count >= required) {
      mode = Healthy;
      count = 0;
    }
  }
};
