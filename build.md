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

- `meshcore.release`, `meshcore.release_prefix`, and optional `meshcore.commit`
- `firmware.advert_name`
- `firmware.admin_password`
- `firmware.room_password`
- MCP23017 address, service switch, and door inputs
- timing and diagnostic settings

The file must remain valid JSON; JSON comments are not supported.

The default configuration explicitly maps every usable MCP23017 contact. Contacts
without an assigned function use their GPIO name and `shorted`/`not shorted`
messages. GPIO_PA7 and GPIO_PB7 must not be used as contact inputs because GPA7
and GPB7 are output-only on the I2C MCP23017; configuration validation rejects
them. See the [Microchip MCP23017/MCP23S17 data
sheet](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP23017-Data-Sheet-DS20001952.pdf).

The default configuration follows the latest stable MeshCore room-server release:

```json
"release": "latest",
"release_prefix": "room-server-v",
"commit": ""
```

The previous pin remains in `_comment_commit` as a reference. To pin again, put a
complete 40-character SHA in `meshcore.commit`; it overrides release selection.
JSON does not support literal comments. Clear both `release` and `commit` only
when you want the latest commit from `meshcore.branch` instead of a release.
The resolved release tag and commit are recorded in the build manifest.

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

## 7. Flash

```bash
./build.sh flash \
  --config config/cert-field-deployment.local.json \
  --port /dev/ttyUSB0
```

Replace `/dev/ttyUSB0` with the reviewed device port. The script shows the
deployment, environment, MeshCore commit, artifact directory, and port before
asking for confirmation.

After confirmation, the script uploads the bootloader, partition table,
application, and required metadata with PlatformIO. It does not create a device
backup or compare the installed and newly built partition tables.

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

The script resolves the latest stable room-server release (or an explicit commit
pin), reapplies the patch to the disposable checkout, and produces a new
timestamped artifact directory. It does not mutate the selected configuration.

## Common failures

- **`pio` not found:** install PlatformIO Core 6.1.19 and open a new terminal.
- **Configuration error:** verify the JSON syntax and the field named in the error.
- **Patch does not apply:** the selected MeshCore commit is not compatible with
  the current extension patch; set an explicit compatible commit pin or update the patch.
- **No unique serial device:** specify the reviewed port with `--port`.
- **Serial permission denied on Linux:** grant your account access to the serial
  device using the mechanism appropriate for your distribution, then reconnect it.
