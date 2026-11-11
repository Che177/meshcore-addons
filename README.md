# MeshCore room-server addons

This repository builds deployment-specific room-server firmware without keeping
MCP23017 or field wiring changes in the MeshCore source repository. The build
uses canonical [`meshcore-dev/MeshCore`](https://github.com/meshcore-dev/MeshCore),
applies a small hardware-neutral extension-hook patch to a managed checkout, and
stages the addon sources into that checkout before invoking PlatformIO.

MeshCore's `room.post`/`MyMesh::addSystemPost()` implementation remains upstream.
This repository owns the MCP23017 driver, service-mode and door-contact behavior,
deployment configuration, build artifacts, and flash workflow.

## Requirements

Install these tools before running the scripts:

- Git
- Python 3.9 or newer
- PlatformIO Core (`pio`)

The scripts check for required tools and print an error when one is missing. They
do not install or modify host tooling automatically.

## Deployment configuration

Configurations are ordinary JSON files under [`config/`](config/). The documented
default is [`config/cert-field-deployment.json`](config/cert-field-deployment.json).
Select another named configuration with `--config`:

```bash
./build.sh --config config/cert-field-deployment.json
```

Each configuration owns all deployment values:

- MeshCore repository, release channel, fallback branch, and optional exact commit
- PlatformIO build platform, base section, optional environment name and port
- Room name, location, and default room/admin passwords
- MCP23017 address, service switch, door names, pins, and post messages
- Debounce, polling, retry, and diagnostic intervals
- Optional MCP23017 contact diagnostics

All usable MCP23017 contact inputs are explicitly listed in the default
configuration. Unassigned contacts use their GPIO pin name and post `shorted` or
`not shorted`. Do not use GPIO_PA7 or GPIO_PB7 as contacts: the MCP23017 datasheet
specifies GPA7 and GPB7 as output-only on the I2C device. The configuration
validator rejects both pins. See the [Microchip MCP23017/MCP23S17 data
sheet](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP23017-Data-Sheet-DS20001952.pdf).

The default `meshcore.release: "latest"` selects the newest published stable
GitHub release whose tag starts with `meshcore.release_prefix` (`room-server-v`).
Drafts and prereleases are excluded. Each build resolves the release again and
records its tag and exact SHA in the manifest; it never rewrites the configuration.
Release lookup failures stop the build rather than falling back to another version.

`meshcore.commit` is empty by default. To pin a future build, set it to a complete
40-character SHA; a nonempty commit takes precedence over release selection.
The previous pin is retained in `_comment_commit` because JSON does not support
comments. To follow a development branch instead, clear both `release` and
`commit`; older configurations without `release` retain their branch behavior.

If `platformio.environment` is empty, the environment is derived as:

```text
<platformio.build_platform>-meshcore-addons
```

The committed configuration contains placeholder room/admin passwords. Treat
real deployment configurations as sensitive and do not commit secrets to this
public repository. Files named `config/*.local.json` are ignored for private
deployment overrides.

## Build

For a complete clean-machine walkthrough, including configuration, artifact
inspection, and flashing, see [`build.md`](build.md).

```bash
./build.sh
```

The build script:

1. Validates the selected configuration.
2. Clones or fetches canonical MeshCore into the ignored `upstream/` directory.
3. Resolves the latest stable room-server release, unless an exact commit overrides it.
4. Applies [`patches/0001-add-room-server-extension-hooks.patch`](patches/0001-add-room-server-extension-hooks.patch).
5. Copies addon sources into the disposable checkout and generates configuration.
6. Creates a deployment-specific PlatformIO environment and builds it.
7. Copies firmware binaries and a reproducibility manifest to:
   `dist/<deployment>/<UTC-build-timestamp>/`.

Normal builds never access or upload to hardware.

## Flash

```bash
./build.sh flash --port /dev/ttyUSB0
```

If exactly one serial device exists, `--port` may be omitted. Before asking
PlatformIO to upload, the script:

1. Shows the deployment, environment, resolved MeshCore SHA, artifacts, and port.
2. Requires confirmation unless `--yes` was supplied.
3. Uploads the firmware with PlatformIO.

The flash command does not create a device backup or compare partition tables.
PlatformIO writes the bootloader, partition table, application, and required
metadata regions for the selected environment.

## MCP23017 diagnostics

Set this deployment value to `true` when troubleshooting:

```json
"diagnostics": {
  "mcp23017_contact_debug": true
}
```

It enables a one-time I²C scan, initialization/register diagnostics, changed raw
snapshots, debounce transitions, post/suppression decisions, and exact system-post
messages. Detailed logging is compiled out when disabled, while concise,
rate-limited initialization/runtime failure messages remain available.

## Repository-generated paths

These paths are intentionally untracked:

- `upstream/` — managed canonical MeshCore checkout
- `.build/` — transient build context
- `dist/` — local firmware binaries and manifests
- `src/generated/` — generated configuration headers
