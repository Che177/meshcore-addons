#!/usr/bin/env python3
import hashlib
import json
import re
from pathlib import Path


PIN_VALUES = {
    **{f"GPIO_PA{index}": index for index in range(7)},
    **{f"GPIO_PB{index}": index + 8 for index in range(7)},
}
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
FULL_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


class ConfigError(ValueError):
    pass


def _require(mapping, key, expected_type, where):
    if key not in mapping:
        raise ConfigError(f"missing {where}.{key}")
    value = mapping[key]
    expected_types = expected_type if isinstance(expected_type, tuple) else (expected_type,)
    expected_name = " or ".join(item.__name__ for item in expected_types)
    if isinstance(value, bool) and bool not in expected_types:
        raise ConfigError(f"{where}.{key} must be {expected_name}")
    if not isinstance(value, expected_type):
        raise ConfigError(f"{where}.{key} must be {expected_name}")
    return value


def _positive_integer(mapping, key, where):
    value = _require(mapping, key, int, where)
    if value <= 0:
        raise ConfigError(f"{where}.{key} must be greater than zero")
    return value


def _input_config(value, where):
    if not isinstance(value, dict):
        raise ConfigError(f"{where} must be an object")
    result = {
        "name": _require(value, "name", str, where).strip(),
        "pin": _require(value, "pin", str, where),
        "active_message": _require(value, "active_message", str, where),
        "inactive_message": _require(value, "inactive_message", str, where),
    }
    if not all((result["name"], result["active_message"], result["inactive_message"])):
        raise ConfigError(f"{where} names and messages cannot be empty")
    if result["pin"] not in PIN_VALUES:
        raise ConfigError(f"{where}.pin must be one of: {', '.join(PIN_VALUES)}")
    return result


def load_and_validate(path):
    config_path = Path(path).resolve()
    try:
        raw = config_path.read_bytes()
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read {config_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError("configuration root must be an object")
    if _require(data, "schema_version", int, "config") != 1:
        raise ConfigError("only schema_version 1 is supported")

    deployment_name = _require(data, "deployment_name", str, "config")
    if not SAFE_NAME.fullmatch(deployment_name):
        raise ConfigError("deployment_name may contain only letters, numbers, '.', '_' and '-'")

    meshcore = _require(data, "meshcore", dict, "config")
    repository = _require(meshcore, "repository", str, "meshcore").strip()
    branch = _require(meshcore, "branch", str, "meshcore").strip()
    commit = _require(meshcore, "commit", str, "meshcore").strip().lower()
    release = _require(meshcore, "release", str, "meshcore").strip() if "release" in meshcore else ""
    release_prefix = _require(meshcore, "release_prefix", str, "meshcore").strip() if "release_prefix" in meshcore else "room-server-v"
    tag = meshcore.get("tag", "")
    if not isinstance(tag, str) or (tag and not re.fullmatch(r"room-server-v[0-9]+[.][0-9]+[.][0-9]+", tag)):
        raise ConfigError("meshcore.tag must be a stable Room Server tag or empty")
    if release not in ("", "latest"):
        raise ConfigError("meshcore.release must be empty or 'latest'")
    if release and not release_prefix:
        raise ConfigError("meshcore.release_prefix cannot be empty")
    if not repository or not branch:
        raise ConfigError("meshcore.repository and meshcore.branch cannot be empty")
    if commit and not FULL_SHA.fullmatch(commit):
        raise ConfigError("meshcore.commit must be empty or a complete 40-character commit SHA")

    platformio = _require(data, "platformio", dict, "config")
    build_platform = _require(platformio, "build_platform", str, "platformio").strip()
    base_section = _require(platformio, "base_section", str, "platformio").strip()
    configured_environment = _require(platformio, "environment", str, "platformio").strip()
    environment = configured_environment or f"{build_platform}-meshcore-addons"
    upload_port = _require(platformio, "upload_port", str, "platformio").strip()
    for label, value in (("build_platform", build_platform),
                         ("base_section", base_section),
                         ("environment", environment)):
        if not SAFE_NAME.fullmatch(value):
            raise ConfigError(f"platformio.{label} contains unsupported characters")

    firmware = _require(data, "firmware", dict, "config")
    firmware_values = {
        "advert_name": _require(firmware, "advert_name", str, "firmware"),
        "advert_lat": _require(firmware, "advert_lat", (int, float), "firmware"),
        "advert_lon": _require(firmware, "advert_lon", (int, float), "firmware"),
        "admin_password": _require(firmware, "admin_password", str, "firmware"),
        "room_password": _require(firmware, "room_password", str, "firmware"),
    }
    if not firmware_values["advert_name"]:
        raise ConfigError("firmware.advert_name cannot be empty")
    if not -90 <= firmware_values["advert_lat"] <= 90:
        raise ConfigError("firmware.advert_lat must be between -90 and 90")
    if not -180 <= firmware_values["advert_lon"] <= 180:
        raise ConfigError("firmware.advert_lon must be between -180 and 180")

    expander = _require(data, "gpio_expander", dict, "config")
    i2c_address = _require(expander, "i2c_address", int, "gpio_expander")
    if not 0x20 <= i2c_address <= 0x27:
        raise ConfigError("gpio_expander.i2c_address must be between 0x20 and 0x27")
    service_switch = _input_config(
        _require(expander, "service_switch", dict, "gpio_expander"),
        "gpio_expander.service_switch",
    )
    raw_doors = _require(expander, "door_inputs", list, "gpio_expander")
    if not raw_doors:
        raise ConfigError("gpio_expander.door_inputs must contain at least one door")
    door_inputs = [
        _input_config(value, f"gpio_expander.door_inputs[{index}]")
        for index, value in enumerate(raw_doors)
    ]
    pins = [service_switch["pin"], *(door["pin"] for door in door_inputs)]
    if len(pins) != len(set(pins)):
        raise ConfigError("service and door inputs must use distinct MCP23017 pins")

    timings = _require(data, "timings", dict, "config")
    timing_values = {
        key: _positive_integer(timings, key, "timings")
        for key in (
            "debounce_ms",
            "poll_interval_ms",
            "initialize_retry_ms",
            "diagnostic_interval_ms",
        )
    }

    diagnostics = _require(data, "diagnostics", dict, "config")
    debug = _require(
        diagnostics, "mcp23017_contact_debug", bool, "diagnostics"
    )

    return {
        "config_path": str(config_path),
        "config_sha256": hashlib.sha256(raw).hexdigest(),
        "deployment_name": deployment_name,
        "meshcore": {
            "repository": repository,
            "branch": branch,
            "commit": commit,
            "tag": tag,
            "release": release,
            "release_prefix": release_prefix,
        },
        "platformio": {
            "build_platform": build_platform,
            "base_section": base_section,
            "environment": environment,
            "upload_port": upload_port,
        },
        "firmware": firmware_values,
        "gpio_expander": {
            "i2c_address": i2c_address,
            "service_switch": service_switch,
            "door_inputs": door_inputs,
        },
        "timings": timing_values,
        "diagnostics": {"mcp23017_contact_debug": debug},
    }


def _c_string(value):
    return json.dumps(value, ensure_ascii=True)


def render_firmware_header(config):
    firmware = config["firmware"]
    return f'''#pragma once

#define ADVERT_NAME {_c_string(firmware["advert_name"])}
#define ADMIN_PASSWORD {_c_string(firmware["admin_password"])}
#define ROOM_PASSWORD {_c_string(firmware["room_password"])}
'''


def render_header(config):
    expander = config["gpio_expander"]
    timings = config["timings"]
    service = expander["service_switch"]
    doors = expander["door_inputs"]
    pin_lines = "\n".join(
        f"static constexpr uint8_t {name} = {value};"
        for name, value in PIN_VALUES.items()
    )
    door_lines = "\n".join(
        "  {%s, %s, %s, %s},"
        % (
            door["pin"],
            _c_string(door["name"]),
            _c_string(door["active_message"]),
            _c_string(door["inactive_message"]),
        )
        for door in doors
    )
    return f'''#pragma once

#include <stddef.h>
#include <stdint.h>

namespace AddonConfig {{

{pin_lines}

static constexpr uint8_t GPIO_EXPANDER_ADDRESS = 0x{expander["i2c_address"]:02X};
static constexpr uint8_t SERVICE_SWITCH_PIN = {service["pin"]};

struct InputConfig {{
  uint8_t pin;
  const char* name;
  const char* active_message;
  const char* inactive_message;
}};

static constexpr InputConfig SERVICE_SWITCH = {{
  SERVICE_SWITCH_PIN,
  {_c_string(service["name"])},
  {_c_string(service["active_message"])},
  {_c_string(service["inactive_message"])},
}};

static constexpr InputConfig DOOR_INPUTS[] = {{
{door_lines}
}};
static constexpr size_t DOOR_INPUT_COUNT = sizeof(DOOR_INPUTS) / sizeof(DOOR_INPUTS[0]);

static constexpr uint32_t DEBOUNCE_MS = {timings["debounce_ms"]};
static constexpr uint32_t POLL_INTERVAL_MS = {timings["poll_interval_ms"]};
static constexpr uint32_t INITIALIZE_RETRY_MS = {timings["initialize_retry_ms"]};
static constexpr uint32_t DIAGNOSTIC_INTERVAL_MS = {timings["diagnostic_interval_ms"]};

}}  // namespace AddonConfig
'''


def render_platformio(config):
    platformio = config["platformio"]
    firmware = config["firmware"]
    # Inherit server sources (including UI) and OTA libraries. Start flags from
    # the board so upstream sample passwords never override deployment defaults.
    server = "env:" + platformio["build_platform"]
    base = platformio["base_section"]
    debug = 1 if config["diagnostics"]["mcp23017_contact_debug"] else 0
    upload_port = (
        f"upload_port = {platformio['upload_port']}\n"
        if platformio["upload_port"]
        else ""
    )
    return f'''[env:{platformio["environment"]}]
extends = {server}
{upload_port}build_flags =
  ${{{base}.build_flags}}
  -I src/helpers/ui/server
  -D ADVERT_LAT={firmware["advert_lat"]}
  -D ADVERT_LON={firmware["advert_lon"]}
  -include examples/simple_room_server/meshcore_addons/generated/FirmwareConfig.h
  -D ENABLE_ROOM_SERVER_EXTENSION=1
  -D ENABLE_MCP23017_CONTACT_DEBUG={debug}
  -I examples/simple_room_server
build_src_filter = ${{{server}.build_src_filter}}
'''
