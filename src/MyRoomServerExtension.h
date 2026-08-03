#pragma once

#include <Arduino.h>
#include <Mesh.h>

#include "AddonMcp23017.h"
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

  struct DebouncedInput {
    bool stable_state;
    bool candidate_state;
    uint32_t candidate_since;
  };

  struct ContactState : DebouncedInput {
    uint8_t pin;
  };

  MyRoomServerExtension() = default;

  void begin() {
    buildConfig();
    Serial.println("MyRoomServerExtension ready");
  }

  void loop(MyMesh& mesh) {
    if (!initialized_) {
      if (timeReached(millis(), next_initialize_attempt_)) {
        initialize();
      }
      return;
    }

    if (!timeReached(millis(), next_poll_)) return;
    next_poll_ = millis() + config_.poll_interval_ms;

    uint16_t snapshot;
    if (!gpio_expander_.readSnapshot(snapshot, config_.i2c_address)) {
      reportFailure("MCP23017 contact snapshot read failed", millis());
      return;
    }

    const bool service_active = Mcp23017Inputs::isContactActive(snapshot, service_switch_pin_);
    if (updateInput(service_active, service_switch_, millis())) {
      service_mode_enabled_ = service_switch_.stable_state;
      mesh.addSystemPost(
        service_mode_enabled_ ? config_.service_switch.active_message : config_.service_switch.inactive_message);
    }

    for (size_t i = 0; i < contact_count_; ++i) {
      ContactState& contact = contacts_[i];
      const bool active = Mcp23017Inputs::isContactActive(snapshot, contact.pin);
      if (!updateInput(active, contact, millis()) || service_mode_enabled_) continue;

      mesh.addSystemPost(contact.stable_state ? config_.contacts[i].active_message : config_.contacts[i].inactive_message);
    }
  }

private:
  static bool timeReached(uint32_t now, uint32_t target) {
    return static_cast<int32_t>(now - target) >= 0;
  }

  void buildConfig() {
    config_.platform = AddonConfig::kPlatform;
    config_.i2c_address = AddonConfig::kI2cAddress;
    config_.service_switch = {"GPIO_PA0", "Service mode enabled", "Service mode disabled"};
    config_.contacts[0] = {"GPIO_PB1", "Side door opened", "Side door closed"};
    config_.contacts[1] = {"GPIO_PB2", "Rear door opened", "Rear door closed"};
    config_.debounce_ms = AddonConfig::kDebounceMs;
    config_.poll_interval_ms = AddonConfig::kPollIntervalMs;
    config_.initialize_retry_ms = AddonConfig::kInitializeRetryMs;
    config_.diagnostic_interval_ms = AddonConfig::kDiagnosticIntervalMs;

    service_switch_pin_ = 0;
    contact_count_ = 2;
    contacts_[0].pin = 9;
    contacts_[1].pin = 10;
    contacts_[0].stable_state = false;
    contacts_[0].candidate_state = false;
    contacts_[0].candidate_since = 0;
    contacts_[1].stable_state = false;
    contacts_[1].candidate_state = false;
    contacts_[1].candidate_since = 0;
  }

  bool initialize() {
    uint16_t input_mask = static_cast<uint16_t>(1) << service_switch_pin_;
    for (size_t i = 0; i < contact_count_; ++i) {
      input_mask |= static_cast<uint16_t>(1) << contacts_[i].pin;
    }

    uint16_t snapshot;
    if (!gpio_expander_.configureInputs(input_mask, config_.i2c_address) ||
        !gpio_expander_.readSnapshot(snapshot, config_.i2c_address)) {
      initialized_ = false;
      next_initialize_attempt_ = millis() + config_.initialize_retry_ms;
      reportFailure("MCP23017 contact inputs unavailable; retrying", millis());
      return false;
    }

    service_switch_.stable_state = Mcp23017Inputs::isContactActive(snapshot, service_switch_pin_);
    service_switch_.candidate_state = service_switch_.stable_state;
    service_switch_.candidate_since = millis();
    service_mode_enabled_ = service_switch_.stable_state;

    for (size_t i = 0; i < contact_count_; ++i) {
      contacts_[i].stable_state = Mcp23017Inputs::isContactActive(snapshot, contacts_[i].pin);
      contacts_[i].candidate_state = contacts_[i].stable_state;
      contacts_[i].candidate_since = millis();
    }

    initialized_ = true;
    next_poll_ = millis() + config_.poll_interval_ms;
    Serial.printf("MCP23017 contact inputs ready at 0x%02X\n", config_.i2c_address);
    return true;
  }

  void reportFailure(const char* message, uint32_t now) {
    if (static_cast<int32_t>(now - next_diagnostic_) < 0) return;
    Serial.println(message);
    next_diagnostic_ = now + config_.diagnostic_interval_ms;
  }

  bool updateInput(bool active, DebouncedInput& input, uint32_t now) {
    if (active != input.candidate_state) {
      input.candidate_state = active;
      input.candidate_since = now;
    }

    if (input.candidate_state == input.stable_state ||
        static_cast<uint32_t>(now - input.candidate_since) < config_.debounce_ms) {
      return false;
    }

    input.stable_state = input.candidate_state;
    return true;
  }

  Config config_{};
  Mcp23017Inputs gpio_expander_{};
  ContactState contacts_[2]{};
  ContactState service_switch_{};
  bool initialized_ = false;
  bool service_mode_enabled_ = false;
  uint32_t next_initialize_attempt_ = 0;
  uint32_t next_poll_ = 0;
  uint32_t next_diagnostic_ = 0;
  uint8_t service_switch_pin_ = 0;
  size_t contact_count_ = 0;
};
