#pragma once

#include <stdint.h>

struct AddonConfig {
  static constexpr const char* kPlatform = "";
  static constexpr uint8_t kI2cAddress = 32;
  static constexpr uint32_t kDebounceMs = 50;
  static constexpr uint32_t kPollIntervalMs = 10;
  static constexpr uint32_t kInitializeRetryMs = 5000;
  static constexpr uint32_t kDiagnosticIntervalMs = 30000;
};
