#!/usr/bin/env python3
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import platform
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ota_capacity(table):
    # Check both application slots in the actual ESP32 binary partition table.
    slots = {}
    for offset in range(0, len(table) - 31, 32):
        magic, kind, subtype, _, size = struct.unpack_from("<HBBII", table, offset)
        if magic != 0x50AA:
            break
        if kind == 0 and subtype in (0x10, 0x11):
            slots[subtype] = size
    if len(slots) != 2:
        raise SystemExit("Expected two OTA app slots in partitions.bin")
    return min(slots.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--context", required=True)
    args = parser.parse_args()

    context = json.loads(Path(args.context).read_text())
    build_dir = (
        Path(context["upstream_dir"]) / ".pio" / "build" / context["environment"]
    )
    if not build_dir.is_dir():
        raise SystemExit(f"build directory not found: {build_dir}")

    artifact_dir = Path(context["artifact_dir"])
    # Keep upstream filenames. USB and OTA can both install the application.
    # The merged image also supplies bootloader, partitions and OTA metadata.
    images = ("firmware.bin", "firmware-merged.bin", "bootloader.bin", "partitions.bin")
    for name in images:
        if not (build_dir / name).is_file() or not (build_dir / name).stat().st_size:
            raise SystemExit(f"Missing or empty build image: {name}")
    capacity = ota_capacity((build_dir / "partitions.bin").read_bytes())
    remaining = capacity - (build_dir / "firmware.bin").stat().st_size
    if remaining < 0:
        raise SystemExit(f"Application exceeds OTA slot by {-remaining} bytes")
    print(f"OTA slot: {capacity} bytes, {remaining} bytes free")
    packages = subprocess.check_output(
        ["pio", "pkg", "list", "-e", context["environment"]],
        cwd=context["upstream_dir"], text=True)
    artifact_dir.mkdir(parents=True, exist_ok=False)
    files = []
    for name in images:
        source = build_dir / name
        destination = artifact_dir / name
        shutil.copy2(source, destination)
        files.append({
            "name": destination.name,
            "size": destination.stat().st_size,
            "sha256": sha256(destination),
        })

    manifest = {
        key: context[key]
        for key in (
            "schema_version",
            "build_timestamp",
            "deployment_name",
            "config_sha256",
            "environment",
            "build_platform",
            "meshcore_repository",
            "meshcore_branch",
            "meshcore_release",
            "meshcore_resolved_release",
            "meshcore_requested_commit",
            "meshcore_resolved_commit",
            "addon_commit",
            "addon_dirty",
            "patch_sha256",
        )
    }
    manifest["ota_slot_bytes"] = capacity
    manifest["ota_free_bytes"] = remaining
    manifest["python"] = platform.python_version()
    manifest["platformio"] = subprocess.check_output(["pio", "--version"], text=True).strip()
    manifest["packages"] = packages.strip().splitlines()
    manifest["files"] = files
    (artifact_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    (artifact_dir / "SHA256SUMS").write_text("".join(
        f"{sha256(path)}  {path.name}\n" for path in sorted(artifact_dir.iterdir())
    ))
    print(artifact_dir)


if __name__ == "__main__":
    main()
