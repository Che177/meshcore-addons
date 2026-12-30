# MeshCore room-server addons

This repository builds deployment-specific room-server firmware without keeping
MCP23017 or field wiring changes in the MeshCore source repository. The build
uses canonical [`meshcore-dev/MeshCore`](https://github.com/meshcore-dev/MeshCore),
applies a small hardware-neutral extension-hook patch to a managed checkout, and
stages the addon sources into that checkout before invoking PlatformIO.

MeshCore's `room.post`/`MyMesh::addSystemPost()` implementation remains upstream.
This repository owns the MCP23017 driver, service mode and GPIO contact monitoring,
deployment configuration, build artifacts, and flash workflow.

The [service mode switch](how-to-build.md#service-mode) turns GPIO reporting
off or on for all contacts. Normal room messaging continues in either state.

## Requirements

Install these tools before running the scripts:

- Git
- Python 3.9 or newer
- PlatformIO Core (`pio`)

The scripts check for required tools and print an error when one is missing. They
do not install or modify host tooling automatically.

## Deployment configuration

By default, `./build.sh` uses [default-room-server-deployment.json](config/default-room-server-deployment.json).
To customize the firmware, copy the default file once, edit your copy, and
select it with `--config`.

```bash
cp -n config/default-room-server-deployment.json config/my-deployment.json
nano config/my-deployment.json
./build.sh --config config/my-deployment.json
```

Each configuration owns all deployment values:

- MeshCore repository, release channel, fallback branch, and optional exact commit
- PlatformIO build platform, base section, optional environment name and port
- Room name, location, and default room/admin passwords
- MCP23017 address, service mode switch, contact names, pins, and post messages
- Debounce, polling, retry, and diagnostic intervals
- Optional MCP23017 contact diagnostics

All usable MCP23017 contact inputs are explicitly listed in the default
configuration. Unassigned contacts use their GPIO pin name and post `shorted` or
`not shorted`. Do not use GPIO_PA7 or GPIO_PB7 as contacts: the MCP23017 datasheet
specifies GPA7 and GPB7 as output-only on the I2C device. The configuration
validator rejects both pins. See the [Microchip MCP23017/MCP23S17 data
sheet](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP23017-Data-Sheet-DS20001952.pdf).

The default pin is `room-server-v1.19.0`. With an empty commit,
`meshcore.release: "latest"` selects the newest published stable
GitHub release whose tag starts with `meshcore.release_prefix` (`room-server-v`).
Drafts and prereleases are excluded. Each build resolves the release again and
records its tag and exact SHA in the manifest; it never rewrites the configuration.
Release lookup failures stop the build rather than falling back to another version.

The pinned 40-character commit takes precedence. Keep `meshcore.tag` and
`meshcore.commit` together so the build can verify the pair. To follow a development branch instead, clear both `release` and
`commit`; older configurations without `release` retain their branch behavior.

If `platformio.environment` is empty, the environment is derived as:

```text
<platformio.build_platform>-meshcore-addons
```

The committed configuration contains placeholder room/admin passwords. Treat
real deployment configurations as sensitive and do not commit secrets to this
public repository. Git ignores `config/my-deployment.json` so you can keep your
settings private.

## Build

For a complete clean-machine walkthrough, including configuration, artifact
inspection, and flashing, see [`how-to-build.md`](how-to-build.md).

```bash
./build.sh
```

The build script:

1. Validates the selected configuration.
2. Clones or fetches canonical MeshCore into the ignored `upstream/` directory.
3. Verifies the pinned release or resolves the selected channel.
4. Applies [`patches/0001-add-room-server-extension-hooks.patch`](patches/0001-add-room-server-extension-hooks.patch).
5. Copies addon sources into the disposable checkout and generates configuration.
6. Creates a deployment-specific PlatformIO environment and builds the application and merged images.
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
