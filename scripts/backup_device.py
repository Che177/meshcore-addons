#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


MAC_PATTERN = re.compile(r"MAC:\s*([0-9a-fA-F:]{17})")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command, capture=False):
    print("+ " + " ".join(str(part) for part in command), file=sys.stderr)
    return subprocess.run(
        [str(part) for part in command],
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
    ).stdout if capture else ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--context", required=True)
    parser.add_argument("--port", required=True)
    args = parser.parse_args()
    context = json.loads(Path(args.context).read_text())

    pio_info = json.loads(run(["pio", "system", "info", "--json-output"], capture=True))
    core_dir = Path(pio_info["core_dir"]["value"])
    python_exe = pio_info["python_exe"]["value"]
    esptool = core_dir / "packages" / "tool-esptoolpy" / "esptool.py"
    if not esptool.is_file():
        raise SystemExit(f"PlatformIO esptool not found: {esptool}; run a build first")

    base_command = [python_exe, esptool, "--chip", "esp32", "--port", args.port]
    identity_output = run([*base_command, "read_mac"], capture=True)
    match = MAC_PATTERN.search(identity_output)
    if not match:
        raise SystemExit("could not determine the connected ESP32 MAC address")
    device_id = match.group(1).lower().replace(":", "")

    backup_dir = Path(context["backup_dir"])
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"{device_id}-full-flash.bin"
    temporary = backup.with_suffix(".bin.incomplete")
    temporary.unlink(missing_ok=True)
    run([
        *base_command,
        "read_flash",
        "0x0",
        str(context["flash_size_bytes"]),
        temporary,
    ])
    if temporary.stat().st_size != context["flash_size_bytes"]:
        raise SystemExit(
            f"backup size is {temporary.stat().st_size}, expected {context['flash_size_bytes']}"
        )
    temporary.replace(backup)

    expected_partitions = (
        Path(context["upstream_dir"])
        / ".pio"
        / "build"
        / context["environment"]
        / "partitions.bin"
    )
    if not expected_partitions.is_file():
        raise SystemExit(f"expected partition table not found: {expected_partitions}")
    expected = expected_partitions.read_bytes()
    offset = context["partition_table_offset"]
    with backup.open("rb") as source:
        source.seek(offset)
        installed = source.read(len(expected))
    partition_layout_matches = installed == expected

    manifest = {
        "schema_version": 1,
        "build_timestamp": context["build_timestamp"],
        "deployment_name": context["deployment_name"],
        "device_id": device_id,
        "port": args.port,
        "flash_size_bytes": context["flash_size_bytes"],
        "backup_file": backup.name,
        "backup_sha256": sha256(backup),
        "meshcore_resolved_commit": context["meshcore_resolved_commit"],
        "addon_commit": context["addon_commit"],
        "partition_table_offset": offset,
        "expected_partition_sha256": sha256(expected_partitions),
        "partition_layout_matches": partition_layout_matches,
    }
    manifest_path = backup_dir / f"{device_id}-backup.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    print(f"Backup: {backup}")
    print(f"SHA-256: {manifest['backup_sha256']}")
    if not partition_layout_matches:
        raise SystemExit(
            "installed partition table differs from the new firmware; backup was kept and flash aborted"
        )


if __name__ == "__main__":
    main()
