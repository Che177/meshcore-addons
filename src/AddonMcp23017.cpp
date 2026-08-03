#include "AddonMcp23017.h"

#include <Wire.h>

namespace {
static constexpr uint8_t MCP23017_IODIRA = 0x00;
static constexpr uint8_t MCP23017_IODIRB = 0x01;
static constexpr uint8_t MCP23017_GPPUA = 0x0C;
static constexpr uint8_t MCP23017_GPPUB = 0x0D;
static constexpr uint8_t MCP23017_GPIOA = 0x12;
static constexpr uint8_t MCP23017_GPIOB = 0x13;
}  // namespace

bool Mcp23017Inputs::readRegister(uint8_t reg, uint8_t& value, uint8_t i2c_address) {
  Wire.beginTransmission(i2c_address);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;

  if (Wire.requestFrom(i2c_address, static_cast<uint8_t>(1)) != 1) return false;
  value = Wire.read();
  return true;
}

bool Mcp23017Inputs::writeRegister(uint8_t reg, uint8_t value, uint8_t i2c_address) {
  Wire.beginTransmission(i2c_address);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool Mcp23017Inputs::setRegisterBits(uint8_t reg, uint8_t bits, uint8_t i2c_address) {
  uint8_t value;
  return readRegister(reg, value, i2c_address) && writeRegister(reg, value | bits, i2c_address);
}

bool Mcp23017Inputs::configureInputs(uint16_t input_mask, uint8_t i2c_address) {
  const uint8_t port_a_mask = input_mask & 0xFF;
  const uint8_t port_b_mask = input_mask >> 8;

  return setRegisterBits(MCP23017_IODIRA, port_a_mask, i2c_address) &&
         setRegisterBits(MCP23017_IODIRB, port_b_mask, i2c_address) &&
         setRegisterBits(MCP23017_GPPUA, port_a_mask, i2c_address) &&
         setRegisterBits(MCP23017_GPPUB, port_b_mask, i2c_address);
}

bool Mcp23017Inputs::readSnapshot(uint16_t& snapshot, uint8_t i2c_address) {
  uint8_t gpio_a;
  uint8_t gpio_b;
  if (!readRegister(MCP23017_GPIOA, gpio_a, i2c_address) ||
      !readRegister(MCP23017_GPIOB, gpio_b, i2c_address)) {
    return false;
  }

  snapshot = static_cast<uint16_t>(gpio_a) |
             (static_cast<uint16_t>(gpio_b) << 8);
  return true;
}

bool Mcp23017Inputs::isContactActive(uint16_t snapshot, uint8_t pin) {
  return (snapshot & (static_cast<uint16_t>(1) << pin)) == 0;
}
