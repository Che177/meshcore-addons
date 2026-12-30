# Build and update a MeshCore Room Server

This guide covers the classic **LILYGO T-Beam ESP32 with SX1262 and 4 MB flash**.
Check the board and radio markings first. The S3 Supreme and SX1276 need different firmware.

The official Room Server distributes messages to clients. This add-on watches
switches connected to an MCP23017 input expander and submits the chosen text
through MeshCore's built-in system posts. The server can run without the expander.

## First-time setup on Ubuntu

Use a terminal. Run each block in order. Internet access is needed for the source
and build tools. PlatformIO downloads the ESP32 compiler on the first build.
A Python virtual environment keeps these tools separate from system programs.

```bash
sudo apt update
sudo apt install git python3 python3-venv g++
python3 -m venv ~/.venvs/meshcore
source ~/.venvs/meshcore/bin/activate
python -m pip install platformio==6.1.19
pio --version
```

Expect PlatformIO Core 6.1.19. If you already have the reviewed repository,
open its directory and skip the download. Otherwise, once these changes are
published, download it with

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone https://github.com/Che177/meshcore-addons.git
cd meshcore-addons
```

## Routine builds

In a new terminal, activate the tools and open the project. The public
configuration is for bench use and contains publicly known passwords.

```bash
source ~/.venvs/meshcore/bin/activate
cd ~/Projects/meshcore-addons
python -m unittest discover -s tests -v
./build.sh
```

The default file is `config/default-room-server-deployment.json`. It uses
GPIO pin names for contact messages. To customize them, follow the steps
under [Private settings and GPIO messages](#private-settings-and-gpio-messages).

The script fetches MeshCore into a disposable folder called `upstream/`.
Keep edits outside that folder. Building leaves connected boards alone.
Wait for “Build complete” and copy the printed artifacts directory.

## Private settings and GPIO messages

Make your private copy once. The first command leaves an existing copy intact.

```bash
cp -n config/default-room-server-deployment.json config/my-deployment.json
nano config/my-deployment.json
```

Set `deployment_name` to `my-deployment` to save builds under `dist/my-deployment/`. Set the advertised
name, coordinates, administrator and room passwords. These are initial defaults.
Existing stored settings can override them. In nano, save with Ctrl+O, Enter,
then exit with Ctrl+X. Keep double quotes and commas in place. JSON has no comments.

The board uses SDA on GPIO 21 and SCL on GPIO 22. The default expander
address is 32 (hexadecimal 0x20). Each configured input has a pull-up.
Closing a contact to ground selects the active message. Opening it selects
the inactive message. For example, you can label the contact on PB1 like this.

```json
{
  "name": "Side door",
  "pin": "GPIO_PB1",
  "active_message": "Side door opened",
  "inactive_message": "Side door closed"
}
```

Edit the matching object in `gpio_expander.door_inputs`. Swap the messages
if your switch operates in reverse. Use each pin once, PA0–PA6 or PB0–PB6,
with the full spelling shown above. PA0 is reserved for the
[service mode switch](#service-mode) by default.
Defaults sample every 10 ms and require 50 ms of stable input.

Set `diagnostics.mcp23017_contact_debug` to true for a bus scan and contact
logs. Return it to false for field use. Build the selected private file with

```bash
./build.sh --config config/my-deployment.json
```

Keep private JSON, generated headers, firmware and logs private. Git ignores
`config/my-deployment.json`, `upstream/` and `dist/`. Never force-add those files.

## Service mode

The service mode switch is the **master switch for GPIO reporting**. With service
mode enabled, the server still monitors all inputs but posts no GPIO contact
state changes to the room. Normal room messaging continues.

By default, wire a maintained switch between **PA0 on the MCP23017** and
**GND**. The switch stays in the position you select.

| Service mode switch | GPIO reporting | Message when switched |
|---|---|---|
| Closed (PA0 grounded) | **Off** | `Service mode enabled` |
| Open (PA0 released) | **On** | `Service mode disabled` |

When reporting resumes, the server uses the current contact states as its
starting point. It reports only new changes and never replays changes that
occurred while reporting was off.

At startup or after the expander reconnects, the server reads the switch
and contacts silently. If the switch is already closed, GPIO reporting
starts disabled.

### Change the service mode switch or messages

In your deployment file, find `service_switch` inside `gpio_expander`.
The default settings are

```json
{
  "name": "Service mode",
  "pin": "GPIO_PA0",
  "active_message": "Service mode enabled",
  "inactive_message": "Service mode disabled"
}
```

Edit the two message fields to change what the room sees. To move the
switch, choose an unused input pin. Rebuild and install the firmware
after changing the file.

### Test service mode

1. Start with the service mode switch open. Change a GPIO contact’s state and
   confirm its message arrives on a logged-in room client.
2. Close the service mode switch. Wait for `Service mode enabled`, then change
   the contact again. Leave it in that state. No contact message should appear.
3. Open the service mode switch. Confirm that only `Service mode disabled` appears.
4. Change the contact once more. Confirm that its message appears exactly once.

## Updating to a newer MeshCore version

1. Open [official MeshCore releases](https://github.com/meshcore-dev/MeshCore/releases).
2. Find the newest stable **Room Server Firmware** entry. Skip prereleases,
   development builds, repeaters and companion firmware.
3. Click its title. Copy the tag from the end of the page address after
   `/releases/tag/`. Click the short commit identifier beside the tag.
   On the commit page, use the copy button beside the commit hash or copy
   all 40 characters after `/commit/` in the address. This SHA identifies
   the exact source revision. For an independent check, run the following
   with your chosen tag. The line ending in `^{}` gives the commit for an
   annotated tag. If only one line appears, use its hash.

   ```bash
   git ls-remote https://github.com/meshcore-dev/MeshCore.git 'refs/tags/room-server-v1.19.0*'
   ```

4. Open `nano config/default-room-server-deployment.json`. For private builds update
   the same fields in the selected local copy too. Each file is independent.
5. Find this section. Replace the quoted values of **commit** and **tag** together.

   ```json
   "meshcore": {
     "repository": "https://github.com/meshcore-dev/MeshCore.git",
     "branch": "dev",
     "release": "latest",
     "release_prefix": "room-server-v",
     "commit": "a2921870ce519bc05db29e1a8aa6d717ba19624c",
     "tag": "room-server-v1.19.0"
   }
   ```

6. Leave the other fields as shown. Pinning keeps future builds on a known
   revision. The script checks the tag against the pin. With `"commit": ""`,
   the tag is ignored and `"release": "latest"` selects the first published
   stable GitHub release matching `room-server-v`, skipping drafts and
   prereleases. Clear the tag too for clarity. Lookup errors stop the build.
   Clearing both release and commit selects the development branch.
7. For example, if a future stable release is tagged `room-server-v1.20.0`,
   change the tag to that value and replace the entire old commit with the
   40-character SHA from that release. Do not reuse the v1.19.0 SHA.
8. Save and run `./build.sh` or the private build command above.
9. Check the printed MeshCore commit and the two resolved fields in the
   manifest below. A patch failure means the upstream integration points
   may have changed. Restore the last working pair and ask a developer to
   review the extension patch. Never bypass the patch check.
10. Bench-test the new `firmware.bin` using the Wi-Fi procedure below
    before visiting the production site.

## Find and verify the images

Each successful build creates `dist/<deployment name>/<UTC timestamp>/`.
Use the exact path printed by the build. This example uses the normal bench build.
Replace the timestamp with yours. Keep the same terminal open.

```bash
images="$PWD/dist/default/20261230T215024Z"
(cd "$images" && sha256sum -c SHA256SUMS)
grep -E 'meshcore_resolved|ota_.*bytes|environment' "$images/manifest.json"
```

Every checksum should say OK. Check the tag, full commit, board environment
and free bytes. The manifest also records tool and library versions. Keep
the whole folder with the matching private settings in a secure place.

| File | Purpose |
|---|---|
| `firmware.bin` | Application image for USB or Wi-Fi OTA updates |
| `firmware-merged.bin` | Combined USB image including startup code, flash layout and application |
| `bootloader.bin`, `partitions.bin` | Individual components already included in the merged image |
| `manifest.json`, `SHA256SUMS` | Build record and file integrity checks |

For an application-only USB update, use a flashing tool that targets the
correct application slot on a board with a compatible bootloader and partition
table. Never write `firmware.bin` at offset zero.

## First USB installation or full recovery

**Erasing destroys the identity, settings and stored data.** Use this procedure
on a new or disposable board, or for approved recovery after accepting data
loss. For a working field server use Wi-Fi instead. Save a verified full flash
backup before destructive work on a production unit. A public key alone cannot
restore the private identity.

Fit the correct antenna, check local radio settings and use a USB data cable.
Close other serial monitors. List the devices and unplug/reconnect only the
test board to identify its entry. Replace the example path with yours.

```bash
ls -l /dev/serial/by-id/
port=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5435028083-if00
tool="$HOME/.platformio/packages/tool-esptoolpy/esptool.py"
sudo "$VIRTUAL_ENV/bin/python" "$tool" --chip esp32 --port "$port" flash_id
```

Confirm classic ESP32, 4 MB flash and the physical SX1262 board. Stop if
unsure. These commands use Ubuntu administrator access for the serial port.
With normal serial access you can omit sudo. Only after checking the target
and checksums, perform the clean installation.

```bash
sudo "$VIRTUAL_ENV/bin/python" "$tool" --chip esp32 --port "$port" erase_flash &&
sudo "$VIRTUAL_ENV/bin/python" "$tool" --chip esp32 --port "$port" --baud 460800 write_flash 0x0 "$images/firmware-merged.bin"
```

Wait for the data verification message and reset. The first boot after erasure
may report a filesystem mount failure as storage is initialized. Investigate
if it repeats on subsequent boots.

## Check the server

Open a serial terminal at 115200 baud with carriage-return line endings.
The installed Python environment includes this terminal. Exit with Ctrl+].

```bash
sudo "$VIRTUAL_ENV/bin/python" -m serial.tools.miniterm --eol CR "$port" 115200
```

Enter these commands one line at a time. The last one posts to the room,
so use it on a test room or announce the test first.

```text
ver
board
get public.key
get name
stats-core
stats-radio
room.post Bench test
```

Record the key and name. Check for a Room ID on startup, rising uptime,
radio statistics and OK for the post. Check reception on a logged-in client
if available. With contacts connected, [test service mode](#test-service-mode).
An unavailable expander retries every five seconds
with warnings limited to once per 30 seconds by default.

## Wi-Fi OTA upgrades

OTA means updating over the air. First test on a spare server with the same
flash layout. This build uses two 1,966,080-byte application slots. The build
checks the new layout only. Confirm the installed layout from the previous
build before field use. Stop if the installed capacity or layout is unknown.
An application update leaves the existing partition table in place.

1. Save the current public key, name and relevant settings. Keep the previous
   working OTA image available. Provide steady power.
2. On the server console enter `start ota`. Note the returned address.
3. Join **MeshCore-OTA** from a nearby phone or computer. Stay connected
   when warned about no internet. The network is open, so use a controlled
   location. Use a phone with the binary saved locally if your normal router
   also uses 192.168.4.1.
4. Open the printed address, normally `http://192.168.4.1/update`. Verify
   the target device. Select firmware and upload **firmware.bin** only.
   Never select filesystem, the merged image or individual boot files.
5. Wait for completion and automatic reboot. Reconnect to the console and
   compare the public key and saved settings. Repeat the checks above and
   test `start ota` again. Reboot to leave update mode.

## Troubleshooting and recovery

- **pio missing** — activate the environment again. For missing Python
  support, check that python3-venv is installed.
- **Build fails** — read the first error. Check JSON punctuation, the tag
  and SHA, internet access and previous working versions. Never flash a
  partial output folder.
- **No serial response** — check the cable, port, permissions, speed and CR
  line ending. Close any monitor before flashing.
- **No expander** — check power, common ground, SDA, SCL and the configured
  address. Enable diagnostics on the bench to see the scan and transitions.
- **OTA unavailable** — check the printed URL, move closer and try another
  Wi-Fi client. After an interrupted upload, allow time for completion.
  If the old application still runs, check identity and retry with a verified
  image. If the server will not boot, check USB logs first. Full USB recovery
  above is the last resort and creates a new identity after erase.
