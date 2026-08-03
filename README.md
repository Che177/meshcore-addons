# MeshCore addon repo

This repository contains the addon-specific implementation needed to build and flash
an override for the upstream MeshCore room-server firmware. The MCP23017 contact
handling now lives here instead of in the upstream MeshCore tree.

## Configuration

Edit [config/addon-config.json](config/addon-config.json) to set:
- platform: leave this empty for the default build, or set a concrete example such as `tbeam-sx1262-room-addon`
- i2c.address: the MCP23017 I2C address. The default `32` is a common address for the MCP23017 breakout used in this flow.
- contacts: each contact entry defines the GPIO pin name plus the message that should be posted when the contact opens or closes.
- service_switch: the service-switch pin and the messages used for service-mode transitions.
- debounce_ms, poll_interval_ms, initialize_retry_ms, diagnostic_interval_ms: timing values for input stability and retry behavior.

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
