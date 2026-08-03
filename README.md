# MeshCore addon repo

This repository contains only the addon-specific pieces needed to build and flash
an override for the upstream MeshCore room-server firmware.

## Configuration

Edit [config/addon-config.json](config/addon-config.json) to set:
- platform: empty by default, or a platform identifier such as `t-beam-foo`
- i2c.address: the MCP23017 I2C address
- contacts: the pin names, open message, and close message
- service_switch: the service-switch pin and messages
- debounce_ms, poll_interval_ms, initialize_retry_ms, diagnostic_interval_ms

## Build

```bash
./build.sh
```

## Flash

```bash
./build.sh flash
```

Use `--force` to skip the confirmation prompt:

```bash
./build.sh flash --force
```
