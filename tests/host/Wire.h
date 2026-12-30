#pragma once
#include "Arduino.h"

inline struct FakeWire {
  bool online = true;
  int probes = 0;
  uint8_t reg[256]{};
  uint8_t address, value;
  int count;
  void beginTransmission(uint8_t) { count = 0; }
  void write(uint8_t byte) {
    if (count++ == 0) address = byte;
    else value = byte;
  }
  int endTransmission(bool = true) {
    if (!count) ++probes;
    if (!online) return 2;
    if (count == 2) reg[address] = value;
    return 0;
  }
  int requestFrom(uint8_t, uint8_t) { return online ? 1 : 0; }
  uint8_t read() { return reg[address]; }
} Wire;
