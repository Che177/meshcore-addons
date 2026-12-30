#include <Arduino.h>

#include "MyMesh.h"
#include "Mcp23017.h"
#include "generated/AddonConfig.h"

namespace {

struct DebouncedInput {
  bool stable_state = false;
  bool candidate_state = false;
  uint32_t candidate_since = 0;
};

class RoomServerContactInputs {
public:
  RoomServerContactInputs()
    : gpio_expander_(AddonConfig::GPIO_EXPANDER_ADDRESS,
                     AddonConfig::DIAGNOSTIC_INTERVAL_MS) {}

  void begin() {
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    Serial.println("MCP23017 debug: contact-input support compiled; begin() entered");
    Serial.printf("MCP23017 debug: board I2C initialized before addon begin, SDA=%d SCL=%d\n",
                  PIN_BOARD_SDA, PIN_BOARD_SCL);
#endif
    initialize(millis());
  }

  void loop(MyMesh& mesh) {
    const uint32_t now = millis();
    if (!initialized_) {
      if (timeReached(now, next_initialize_attempt_)) initialize(now);
      return;
    }

    if (!timeReached(now, next_poll_)) return;
    next_poll_ = now + AddonConfig::POLL_INTERVAL_MS;

    uint16_t snapshot;
    if (!gpio_expander_.readSnapshot(snapshot)) {
      // Power loss can clear pull-ups. Schedule a full retry without sleeping
      // in the mesh loop or treating a failed read as a contact transition.
      initialized_ = false;
      next_initialize_attempt_ = now + AddonConfig::INITIALIZE_RETRY_MS;
      reportFailure("MCP23017 contact snapshot read failed; retrying", now);
      return;
    }

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    if (snapshot != last_snapshot_) {
      Serial.printf("MCP23017 debug: raw snapshot changed GPIOA=0x%02X GPIOB=0x%02X\n",
                    snapshot & 0xFF, (snapshot >> 8) & 0xFF);
    }
#endif
    last_snapshot_ = snapshot;

    const bool service_active = contactActive(snapshot, AddonConfig::SERVICE_SWITCH_PIN);
    const bool service_changed = updateInput(
      service_active, service_switch_, AddonConfig::SERVICE_SWITCH.name, now);

    if (service_changed) {
      service_mode_enabled_ = service_switch_.stable_state;
      post(mesh, service_mode_enabled_
                   ? AddonConfig::SERVICE_SWITCH.active_message
                   : AddonConfig::SERVICE_SWITCH.inactive_message);

      if (!service_mode_enabled_) {
        // Re-baseline the doors so a transition started during servicing cannot
        // be emitted after service mode is disabled.
        for (size_t i = 0; i < AddonConfig::DOOR_INPUT_COUNT; ++i) {
          setInitialState(door_inputs_[i],
                          contactActive(snapshot, AddonConfig::DOOR_INPUTS[i].pin), now);
        }
        return;
      }
    }

    for (size_t i = 0; i < AddonConfig::DOOR_INPUT_COUNT; ++i) {
      const AddonConfig::InputConfig& config = AddonConfig::DOOR_INPUTS[i];
      const bool active = contactActive(snapshot, config.pin);
      if (!updateInput(active, door_inputs_[i], config.name, now)) continue;

      const char* message = door_inputs_[i].stable_state
                              ? config.active_message
                              : config.inactive_message;
      // Keep debouncing during service, but publish only service changes.
      if (service_mode_enabled_) {
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
        Serial.printf("MCP23017 debug: suppressed by service mode: %s\n", message);
#endif
      } else {
        post(mesh, message);
      }
    }
  }

private:
  static bool timeReached(uint32_t now, uint32_t target) {
    return static_cast<int32_t>(now - target) >= 0;
  }

  static bool contactActive(uint16_t snapshot, uint8_t pin) {
    // All electrical inversion is centralized here: a pulled-up input is active
    // when its contact closes and drives the MCP23017 bit low.
    return Mcp23017::isContactActive(snapshot, pin);
  }

  static void setInitialState(DebouncedInput& input, bool state, uint32_t now) {
    input.stable_state = state;
    input.candidate_state = state;
    input.candidate_since = now;
  }

  bool initialize(uint32_t now) {
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    gpio_expander_.scanBusOnce();
#endif

    uint16_t input_mask = static_cast<uint16_t>(1) << AddonConfig::SERVICE_SWITCH_PIN;
    for (size_t i = 0; i < AddonConfig::DOOR_INPUT_COUNT; ++i) {
      input_mask |= static_cast<uint16_t>(1) << AddonConfig::DOOR_INPUTS[i].pin;
    }

    uint16_t snapshot;
    if (!gpio_expander_.probe() ||
        !gpio_expander_.configureActiveInputs(input_mask) ||
        !gpio_expander_.readSnapshot(snapshot)) {
      initialized_ = false;
      next_initialize_attempt_ = now + AddonConfig::INITIALIZE_RETRY_MS;
      reportFailure("MCP23017 contact inputs unavailable; retrying", now);
      return false;
    }

    // At boot and reconnect the first sample is a baseline, never an event.
    setInitialState(service_switch_,
                    contactActive(snapshot, AddonConfig::SERVICE_SWITCH_PIN), now);
    service_mode_enabled_ = service_switch_.stable_state;
    for (size_t i = 0; i < AddonConfig::DOOR_INPUT_COUNT; ++i) {
      setInitialState(door_inputs_[i],
                      contactActive(snapshot, AddonConfig::DOOR_INPUTS[i].pin), now);
    }

    initialized_ = true;
    last_snapshot_ = snapshot;
    next_poll_ = now + AddonConfig::POLL_INTERVAL_MS;
    Serial.printf("MCP23017 contact inputs ready at 0x%02X\n",
                  AddonConfig::GPIO_EXPANDER_ADDRESS);

#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    Serial.printf("MCP23017 debug: initial GPIOA=0x%02X GPIOB=0x%02X service=%s\n",
                  snapshot & 0xFF, (snapshot >> 8) & 0xFF,
                  service_mode_enabled_ ? "enabled" : "disabled");
    for (size_t i = 0; i < AddonConfig::DOOR_INPUT_COUNT; ++i) {
      Serial.printf("MCP23017 debug: initial %s=%s\n",
                    AddonConfig::DOOR_INPUTS[i].name,
                    door_inputs_[i].stable_state ? "active" : "inactive");
    }
#endif
    return true;
  }

  bool updateInput(bool active, DebouncedInput& input, const char* name, uint32_t now) {
    if (active != input.candidate_state) {
      input.candidate_state = active;
      input.candidate_since = now;
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
      Serial.printf("MCP23017 debug: candidate %s -> %s\n",
                    name, active ? "active" : "inactive");
#endif
    }

    if (input.candidate_state == input.stable_state ||
        static_cast<uint32_t>(now - input.candidate_since) < AddonConfig::DEBOUNCE_MS) {
      return false;
    }

    input.stable_state = input.candidate_state;
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    Serial.printf("MCP23017 debug: accepted %s -> %s\n",
                  name, input.stable_state ? "active" : "inactive");
#endif
    return true;
  }

  void post(MyMesh& mesh, const char* message) {
#if defined(ENABLE_MCP23017_CONTACT_DEBUG) && ENABLE_MCP23017_CONTACT_DEBUG == 1
    Serial.printf("MCP23017 debug: MyMesh::addSystemPost(\"%s\")\n", message);
#endif
    // Native Room Server owns identity, storage and delivery, just as for room.post.
    mesh.addSystemPost(message);
  }

  void reportFailure(const char* message, uint32_t now) {
    if (!timeReached(now, next_diagnostic_)) return;
    Serial.println(message);
    next_diagnostic_ = now + AddonConfig::DIAGNOSTIC_INTERVAL_MS;
  }

  Mcp23017 gpio_expander_;
  DebouncedInput service_switch_{};
  DebouncedInput door_inputs_[AddonConfig::DOOR_INPUT_COUNT]{};
  bool initialized_ = false;
  bool service_mode_enabled_ = false;
  uint16_t last_snapshot_ = 0;
  uint32_t next_initialize_attempt_ = 0;
  uint32_t next_poll_ = 0;
  uint32_t next_diagnostic_ = 0;
};

RoomServerContactInputs contact_inputs;

}  // namespace

void roomServerExtensionBegin() {
  contact_inputs.begin();
}

void roomServerExtensionLoop(MyMesh& mesh) {
  contact_inputs.loop(mesh);
}
