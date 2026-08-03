#pragma once

#include <Arduino.h>

class Mcp23017 {
public:
  Mcp23017(uint8_t address, uint32_t diagnostic_interval_ms)
    : address_(address), diagnostic_interval_ms_(diagnostic_interval_ms) {}

  bool probe();
  bool configureActiveInputs(uint16_t input_mask);
  bool readSnapshot(uint16_t& snapshot);

  static bool isContactActive(uint16_t snapshot, uint8_t pin) {
    return (snapshot & (static_cast<uint16_t>(1) << pin)) == 0;
  }

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
  void scanBusOnce();
#endif

private:
  bool readRegister(uint8_t reg, uint8_t& value);
  bool writeRegister(uint8_t reg, uint8_t value);

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
  void reportI2cFailure(const char* operation, uint8_t reg, uint8_t detail);
#endif

  uint8_t address_;
  uint32_t diagnostic_interval_ms_;
  uint32_t next_failure_log_ = 0;
};
