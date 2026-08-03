#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
config_path = ROOT / "config" / "addon-config.json"
out_path = ROOT / "platformio.local.ini"

import sys
sys.path.append(str(ROOT / "scripts"))
from load_config import load_jsonc

cfg = load_jsonc(config_path)

platform = cfg.get("platform", "") or ""
i2c_address = cfg.get("i2c", {}).get("address", 32)

content = f'''[env:Tbeam_SX1262_room_server]
build_flags =
  ${{Tbeam_SX1262_room_server.build_flags}}
  -D ROOM_SERVER_EXTENSION_CLASS=MyRoomServerExtension
  -D ROOM_SERVER_PLATFORM=\"{platform}\"
  -D ROOM_SERVER_I2C_ADDRESS={i2c_address}
build_src_filter =
  ${{Tbeam_SX1262_room_server.build_src_filter}}
  +<../meshcore-addon/src>
'''

out_path.write_text(content)
print(out_path)
