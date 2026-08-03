#include "Mcp23017.h"

#include <Wire.h>

namespace {
constexpr uint8_t IODIRA = 0x00;
constexpr uint8_t IODIRB = 0x01;
constexpr uint8_t GPPUA = 0x0C;
constexpr uint8_t GPPUB = 0x0D;
constexpr uint8_t GPIOA = 0x12;
constexpr uint8_t GPIOB = 0x13;
}

bool Mcp23017::probe() {
  Wire.beginTransmission(address_);
  const uint8_t error = Wire.endTransmission();
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
  if (error == 0) {
    Serial.printf("MCP23017 debug: address 0x%02X acknowledged\n", address_);
  } else {
    reportI2cFailure("probe", 0xFF, error);
  }
#endif
  return error == 0;
}

bool Mcp23017::writeRegister(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(address_);
  Wire.write(reg);
  Wire.write(value);
  const uint8_t error = Wire.endTransmission();
  if (error == 0) return true;

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
  reportI2cFailure("write", reg, error);
#endif
  return false;
}

bool Mcp23017::readRegister(uint8_t reg, uint8_t& value) {
  Wire.beginTransmission(address_);
  Wire.write(reg);
  const uint8_t select_error = Wire.endTransmission(false);
  if (select_error != 0) {
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    reportI2cFailure("select", reg, select_error);
#endif
    return false;
  }

  const uint8_t received = Wire.requestFrom(address_, static_cast<uint8_t>(1));
  if (received != 1) {
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    reportI2cFailure("read", reg, received);
#endif
    return false;
  }

  value = Wire.read();
  return true;
}

bool Mcp23017::configureActiveInputs(uint16_t input_mask) {
  uint8_t direction_a;
  uint8_t direction_b;
  uint8_t pullups_a;
  uint8_t pullups_b;

  if (!readRegister(IODIRA, direction_a) ||
      !readRegister(IODIRB, direction_b) ||
      !readRegister(GPPUA, pullups_a) ||
      !readRegister(GPPUB, pullups_b)) {
    return false;
  }

  const uint8_t mask_a = static_cast<uint8_t>(input_mask & 0xFF);
  const uint8_t mask_b = static_cast<uint8_t>((input_mask >> 8) & 0xFF);

  // Read-modify-write leaves every unused expander pin in its existing state.
  const bool configured =
    writeRegister(IODIRA, direction_a | mask_a) &&
    writeRegister(IODIRB, direction_b | mask_b) &&
    writeRegister(GPPUA, pullups_a | mask_a) &&
    writeRegister(GPPUB, pullups_b | mask_b);

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
  if (configured) {
    Serial.println("MCP23017 debug: direction and pull-up configuration succeeded");
  }
#endif
  return configured;
}

bool Mcp23017::readSnapshot(uint16_t& snapshot) {
  uint8_t gpio_a;
  uint8_t gpio_b;
  if (!readRegister(GPIOA, gpio_a) || !readRegister(GPIOB, gpio_b)) return false;

  snapshot = static_cast<uint16_t>(gpio_a) |
             (static_cast<uint16_t>(gpio_b) << 8);
  return true;
}

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
void Mcp23017::scanBusOnce() {
  static bool already_scanned = false;
  if (already_scanned) return;
  already_scanned = true;

  Serial.println("MCP23017 debug: scanning I2C bus");
  uint8_t found = 0;
  for (uint8_t address = 1; address < 127; ++address) {
    Wire.beginTransmission(address);
    const uint8_t error = Wire.endTransmission();
    if (error == 0) {
      Serial.printf("I2C device found at 0x%02X\n", address);
      ++found;
    } else if (error == 4) {
      Serial.printf("Unknown I2C error at 0x%02X\n", address);
    }
  }
  Serial.printf("I2C scan complete: %u device(s)\n", found);
}

void Mcp23017::reportI2cFailure(const char* operation, uint8_t reg, uint8_t detail) {
  const uint32_t now = millis();
  if (static_cast<int32_t>(now - next_failure_log_) < 0) return;
  next_failure_log_ = now + diagnostic_interval_ms_;
  if (reg == 0xFF) {
    Serial.printf("MCP23017 debug: address 0x%02X did not acknowledge: error=%u\n",
                  address_, detail);
  } else {
    Serial.printf("MCP23017 debug: %s register 0x%02X failed: detail=%u\n",
                  operation, reg, detail);
  }
}
#endif
