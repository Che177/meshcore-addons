#pragma once

#include <Arduino.h>
#include <Mesh.h>

#include "generated/AddonConfig.h"

class MyRoomServerExtension {
public:
  struct ContactConfig {
    const char* pin_name;
    const char* active_message;
    const char* inactive_message;
  };

  struct Config {
    const char* platform;
    uint8_t i2c_address;
    ContactConfig service_switch;
    ContactConfig contacts[2];
    uint32_t debounce_ms;
    uint32_t poll_interval_ms;
    uint32_t initialize_retry_ms;
    uint32_t diagnostic_interval_ms;
  };

  MyRoomServerExtension() = default;

  void begin() {
    Serial.println("MyRoomServerExtension ready");
  }

  void loop(MyMesh&) {
    // Add addon-specific GPIO/contact handling here.
  }
};
