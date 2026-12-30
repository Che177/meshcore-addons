#pragma once
#include <cstdint>
#include <cstdio>

inline uint32_t now;
inline uint32_t millis() { return now; }
inline struct Console {
  void println(const char*) {}
  void printf(const char*, ...) {}
} Serial;
