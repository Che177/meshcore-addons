#pragma once

#include <Arduino.h>
#include <stdint.h>

class Mcp23017Inputs {
public:
  bool configureInputs(uint16_t input_mask, uint8_t i2c_address);
  bool readSnapshot(uint16_t& snapshot, uint8_t i2c_address);

  static bool isContactActive(uint16_t snapshot, uint8_t pin);

private:
  bool readRegister(uint8_t reg, uint8_t& value, uint8_t i2c_address);
  bool writeRegister(uint8_t reg, uint8_t value, uint8_t i2c_address);
  bool setRegisterBits(uint8_t reg, uint8_t bits, uint8_t i2c_address);
};
