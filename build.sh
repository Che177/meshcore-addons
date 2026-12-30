#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UPSTREAM_DIR="$ROOT_DIR/upstream"
DEFAULT_CONFIG="$ROOT_DIR/config/default-room-server-deployment.json"

ACTION="build"
CONFIG_FILE="$DEFAULT_CONFIG"
UPLOAD_PORT=""
ASSUME_YES=0

usage() {
  cat <<'EOF'
Usage: ./build.sh [build|flash] [options]

Options:
  --config FILE  Named deployment configuration (default: default-room-server-deployment.json)
  --port PORT    Serial port used for upload
  --yes          Skip the flash confirmation prompt
  -h, --help     Show this help

The build command never accesses or uploads to attached hardware. The flash
command builds first, confirms the target, and uploads the firmware.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    build|flash)
      ACTION="$1"
      shift
      ;;
    --config)
      [[ $# -ge 2 ]] || { echo "error: --config requires a file" >&2; exit 2; }
      CONFIG_FILE="$2"
      shift 2
      ;;
    --port)
      [[ $# -ge 2 ]] || { echo "error: --port requires a serial port" >&2; exit 2; }
      UPLOAD_PORT="$2"
      shift 2
      ;;
    --yes)
      ASSUME_YES=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

for required_tool in git python3 pio; do
  if ! command -v "$required_tool" >/dev/null 2>&1; then
    echo "error: required tool '$required_tool' is not installed" >&2
    echo "See README.md for installation instructions; this script does not install host tools." >&2
    exit 1
  fi
done

if [[ ! -f "$CONFIG_FILE" && -f "$ROOT_DIR/$CONFIG_FILE" ]]; then
  CONFIG_FILE="$ROOT_DIR/$CONFIG_FILE"
fi
if [[ ! -f "$CONFIG_FILE" ]]; then
  echo "error: deployment configuration not found: $CONFIG_FILE" >&2
  exit 2
fi

BUILD_TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
CONTEXT_FILE="$ROOT_DIR/.build/context-$BUILD_TIMESTAMP.json"

python3 "$ROOT_DIR/scripts/prepare_build.py" \
  --config "$CONFIG_FILE" \
  --upstream "$UPSTREAM_DIR" \
  --timestamp "$BUILD_TIMESTAMP" \
  --context-out "$CONTEXT_FILE"

ENVIRONMENT="$(python3 "$ROOT_DIR/scripts/json_value.py" "$CONTEXT_FILE" environment)"
DEPLOYMENT="$(python3 "$ROOT_DIR/scripts/json_value.py" "$CONTEXT_FILE" deployment_name)"
MESHCORE_COMMIT="$(python3 "$ROOT_DIR/scripts/json_value.py" "$CONTEXT_FILE" meshcore_resolved_commit)"
CONFIGURED_PORT="$(python3 "$ROOT_DIR/scripts/json_value.py" "$CONTEXT_FILE" upload_port)"
ARTIFACT_DIR="$(python3 "$ROOT_DIR/scripts/json_value.py" "$CONTEXT_FILE" artifact_dir)"

echo
echo "Building deployment: $DEPLOYMENT"
echo "PlatformIO environment: $ENVIRONMENT"
echo "MeshCore commit: $MESHCORE_COMMIT"
# Upstream mergebin builds the OTA application and combines USB boot images.
unset MERGED_BIN_PATH
# Stabilize compiler date macros (including RadioLib) across clean rebuilds.
SOURCE_DATE_EPOCH="$(git -C "$UPSTREAM_DIR" log -1 --format=%ct)"
export SOURCE_DATE_EPOCH
rm -f "$UPSTREAM_DIR/.pio/build/$ENVIRONMENT/firmware-merged.bin"
pio run --project-dir "$UPSTREAM_DIR" --environment "$ENVIRONMENT" --target mergebin
python3 "$ROOT_DIR/scripts/package_build.py" --context "$CONTEXT_FILE"

echo
echo "Build complete"
echo "Artifacts: $ARTIFACT_DIR"

if [[ "$ACTION" != "flash" ]]; then
  exit 0
fi

if [[ -z "$UPLOAD_PORT" ]]; then
  UPLOAD_PORT="$CONFIGURED_PORT"
fi
if [[ -z "$UPLOAD_PORT" ]]; then
  UPLOAD_PORT="$(python3 "$ROOT_DIR/scripts/detect_serial_port.py")"
fi

echo
echo "Flash request"
echo "  Deployment: $DEPLOYMENT"
echo "  Environment: $ENVIRONMENT"
echo "  MeshCore commit: $MESHCORE_COMMIT"
echo "  Artifacts: $ARTIFACT_DIR"
echo "  Serial port: $UPLOAD_PORT"

if [[ "$ASSUME_YES" != 1 ]]; then
  read -r -p "Flash this device? [y/N] " response
  case "$response" in
    [yY]|[yY][eE][sS]) ;;
    *) echo "Aborted."; exit 0 ;;
  esac
fi

echo "Uploading firmware..."
pio run \
  --project-dir "$UPSTREAM_DIR" \
  --environment "$ENVIRONMENT" \
  --target upload \
  --upload-port "$UPLOAD_PORT"
