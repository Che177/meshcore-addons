# Build and flash from a clean checkout

This guide starts with no local MeshCore checkout. The addon build script fetches
canonical MeshCore, applies the room-server extension patch, stages the configured
addon, and runs PlatformIO.

## 1. Install the required tools

You need:

- Git
- Python 3.9 or newer
- PlatformIO Core 6.1.19

One way to install PlatformIO without modifying the system Python environment is:

```bash
pipx install platformio==6.1.19
```

If `pipx` is not installed, install it using your operating system's package
manager. Open a new terminal if `pipx` adds its binary directory to your path.

Verify the tools:

```bash
git --version
python3 --version
pio --version
```

The build script reports missing tools but does not install anything automatically.

## 2. Clone the addon repository

```bash
git clone https://github.com/Che177/meshcore-addons.git
cd meshcore-addons
git branch --show-current
```

The final command should print `main`.

Do not clone MeshCore separately. The build script manages its own ignored
checkout under `upstream/`.

## 3. Create a private deployment configuration

The committed configuration can be built as-is, but it contains public placeholder
passwords. Copy it before entering real deployment values:

```bash
cp config/cert-field-deployment.json config/cert-field-deployment.local.json
```

Files matching `config/*.local.json` are ignored by Git. Edit the new file with
your preferred text editor, for example:

```bash
nano config/cert-field-deployment.local.json
```

Review at least:

- `meshcore.commit`
- `firmware.advert_name`
- `firmware.admin_password`
- `firmware.room_password`
- MCP23017 address, service switch, and door inputs
- timing and diagnostic settings

The file must remain valid JSON; JSON comments are not supported.

The default configuration pins this tested MeshCore commit:

```text
626a82fd309c2cde9921a64102e28140b9883a6e
```

Set `meshcore.commit` to an empty string only when you intentionally want the
latest commit from the configured `meshcore.branch`. The resolved commit is
recorded in the build manifest, and the configuration file is not rewritten.

## 4. Build the firmware

```bash
./build.sh --config config/cert-field-deployment.local.json
```

For a build using the committed public configuration instead:

```bash
./build.sh
```

The first build takes longer because it clones MeshCore and downloads PlatformIO
dependencies. A successful build reports this environment:

```text
Tbeam_SX1262_room_server-meshcore-addons
```

Nothing is uploaded to hardware during a normal build.

## 5. Find the output

Firmware binaries and their manifest are written to:

```text
dist/cert-field-deployment/<UTC-build-timestamp>/
```

The directory contains:

- `firmware.bin`
- `bootloader.bin`
- `partitions.bin`
- `manifest.json`

Check `manifest.json` for the exact MeshCore commit, addon commit, configuration
hash, environment, file sizes, and binary hashes used by that build.

## 6. Identify the serial port

Connect the LilyGO T-Beam SX1262 and list serial devices:

```bash
pio device list --serial
```

Typical Linux ports look like `/dev/ttyUSB0` or `/dev/ttyACM0`. On macOS they
usually begin with `/dev/cu.`.

If exactly one serial device is connected, the flash command can detect it. Using
`--port` explicitly is safer.

## 7. Back up and flash

```bash
./build.sh flash \
  --config config/cert-field-deployment.local.json \
  --port /dev/ttyUSB0
```

Replace `/dev/ttyUSB0` with the reviewed device port. The script shows the
deployment, environment, MeshCore commit, artifact directory, and port before
asking for confirmation.

After confirmation, it must complete these steps before uploading:

1. Read the connected ESP32 MAC address.
2. Read and verify the complete 4 MiB flash image.
3. Store a SHA-256 manifest beside the backup.
4. Compare the installed and newly built partition tables.
5. Abort if backup or partition verification fails.
6. Upload only after every preservation check passes.

Sensitive backups are kept outside the build artifacts at:

```text
backups/cert-field-deployment/<UTC-build-timestamp>/<device-MAC>-full-flash.bin
```

The complete `backups/` directory is ignored by Git. Do not publish it because it
contains the device identity, private key, settings, filesystem, and previous
firmware.

## 8. Enable MCP23017 diagnostics when needed

In the selected configuration, change:

```json
"diagnostics": {
  "mcp23017_contact_debug": true
}
```

Build again. The diagnostic path adds a one-time I2C scan and transition logging
without changing the independent room-server extension feature flag. Return this
value to `false` for the normal field build.

## 9. Rebuild later

Run the same command again:

```bash
./build.sh --config config/cert-field-deployment.local.json
```

The script fetches the configured MeshCore branch, checks out the configured
commit, reapplies the patch to the disposable checkout, and produces a new
timestamped artifact directory. It does not mutate the selected configuration.

## Common failures

- **`pio` not found:** install PlatformIO Core 6.1.19 and open a new terminal.
- **Configuration error:** verify the JSON syntax and the field named in the error.
- **Patch does not apply:** the selected MeshCore commit is not compatible with
  the current extension patch; return to the tested pinned commit or update the patch.
- **No unique serial device:** specify the reviewed port with `--port`.
- **Partition layout differs:** the full backup is retained, but flashing is
  intentionally aborted. Review the old and new layouts before proceeding.
- **Serial permission denied on Linux:** grant your account access to the serial
  device using the mechanism appropriate for your distribution, then reconnect it.

Full raw-flash restoration is intentionally not automated. See the restoration
section in [`README.md`](README.md) before attempting recovery.
