# MeshCore room-server addons

This repository builds deployment-specific room-server firmware without keeping
MCP23017 or field wiring changes in the MeshCore source repository. The build
uses canonical [`meshcore-dev/MeshCore`](https://github.com/meshcore-dev/MeshCore),
applies a small hardware-neutral extension-hook patch to a managed checkout, and
stages the addon sources into that checkout before invoking PlatformIO.

MeshCore's `room.post`/`MyMesh::addSystemPost()` implementation remains upstream.
This repository owns the MCP23017 driver, service-mode and door-contact behavior,
deployment configuration, build artifacts, and safe flash workflow.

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

- MeshCore repository, branch, and optional exact commit
- PlatformIO build platform, base section, optional environment name and port
- Flash size and partition-table offset used by backup verification
- Room name, location, and default room/admin passwords
- MCP23017 address, service switch, door names, pins, and post messages
- Debounce, polling, retry, and diagnostic intervals
- Optional MCP23017 contact diagnostics

`meshcore.commit` should normally contain a complete 40-character SHA. If it is
an empty string, the build resolves the latest commit from the configured branch
(normally `upstream/dev`) and records that resolved SHA in the build manifest; it
does not rewrite the JSON file.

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
inspection, backup, and flashing, see [`build.md`](build.md).

```bash
./build.sh
```

The build script:

1. Validates the selected configuration.
2. Clones or fetches canonical MeshCore into the ignored `upstream/` directory.
3. Checks out the configured commit, or resolves current `dev` when empty.
4. Applies [`patches/0001-add-room-server-extension-hooks.patch`](patches/0001-add-room-server-extension-hooks.patch).
5. Copies addon sources into the disposable checkout and generates configuration.
6. Creates a deployment-specific PlatformIO environment and builds it.
7. Copies firmware binaries and a reproducibility manifest to:
   `dist/<deployment>/<UTC-build-timestamp>/`.

Normal builds never access or upload to hardware.

## Flash with configuration preservation

```bash
./build.sh flash --port /dev/ttyUSB0
```

If exactly one serial device exists, `--port` may be omitted. Before asking
PlatformIO to upload, the script:

1. Shows the deployment, environment, resolved MeshCore SHA, artifacts, and port.
2. Requires confirmation unless `--yes` was supplied.
3. Reads the entire ESP32 flash into a timestamped backup.
4. Verifies the backup size and records its SHA-256 digest.
5. Compares the installed partition table with the newly built table.
6. Aborts without uploading if any backup or compatibility check fails.

Sensitive backups are stored separately from build artifacts:

```text
backups/<deployment>/<UTC-build-timestamp>/<device-MAC>-full-flash.bin
```

The adjacent backup manifest records the device, firmware revisions, hashes, and
partition check. The complete `backups/` tree is Git-ignored and must never be
published as a CI or release artifact.

Normal PlatformIO upload does not intentionally erase settings partitions. The
raw backup provides recovery for identity keys, settings, filesystem contents,
partition table, and the previous application if a recovery is later required.

## Restoring a backup

Restoration is deliberately not automated because writing a full raw image to
the wrong ESP32 is destructive. To recover a device:

1. Verify the device MAC and the SHA-256 value in its backup manifest.
2. Disconnect every other serial ESP32.
3. Locate PlatformIO's `core_dir` and `python_exe` with:
   `pio system info --json-output`.
4. Use that Python executable with
   `<core_dir>/packages/tool-esptoolpy/esptool.py`.
5. After substituting the reviewed port and backup path, run:

```text
<python_exe> <core_dir>/packages/tool-esptoolpy/esptool.py \
  --chip esp32 --port <serial-port> write_flash 0x0 <full-flash-backup.bin>
```

This overwrites the complete target flash. Review the backup manifest and target
device again immediately before running it.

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
- `backups/` — sensitive full-device backups
- `src/generated/` — generated configuration headers
