#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UPSTREAM_DIR="$ROOT_DIR/upstream"
ADDON_SRC_DIR="$ROOT_DIR/src"
PLATFORMIO_LOCAL="$ROOT_DIR/platformio.local.ini"
CONFIG_FILE="$ROOT_DIR/config/addon-config.json"
PLATFORM=""
I2C_ADDRESS="32"

if [[ -f "$CONFIG_FILE" ]]; then
  PLATFORM="$(python3 - <<'PY' "$CONFIG_FILE"
import sys
sys.path.append('/home/user/Projects-PR/meshcore-addon/scripts')
from load_config import load_jsonc
with open(sys.argv[1]) as fh:
    data = load_jsonc(sys.argv[1])
print(data.get('platform', ''))
PY
)"
  I2C_ADDRESS="$(python3 - <<'PY' "$CONFIG_FILE"
import sys
sys.path.append('/home/user/Projects-PR/meshcore-addon/scripts')
from load_config import load_jsonc
with open(sys.argv[1]) as fh:
    data = load_jsonc(sys.argv[1])
print(data.get('i2c', {}).get('address', 32))
PY
)"
fi

if [[ ! -d "$UPSTREAM_DIR/.git" ]]; then
  echo "Cloning upstream MeshCore into $UPSTREAM_DIR"
  git clone --depth 1 https://github.com/meshcore-dev/MeshCore.git "$UPSTREAM_DIR"
else
  echo "Updating upstream MeshCore checkout"
  git -C "$UPSTREAM_DIR" pull --ff-only
fi

python3 "$ROOT_DIR/scripts/generate_platformio_override.py"
python3 "$ROOT_DIR/scripts/render_header.py"

cd "$UPSTREAM_DIR"
pio run -e Tbeam_SX1262_room_server

if [[ "${1:-}" == "flash" ]]; then
  if [[ "${2:-}" != "--force" ]]; then
    read -r -p "Are you sure you want to flash the board? [y/N] " response
    case "$response" in
      [yY][eE][sS]|[yY]) ;;
      *) echo "Aborted."; exit 0 ;;
    esac
  fi
  echo "Flashing firmware..."
  pio run -e Tbeam_SX1262_room_server -t upload
fi
