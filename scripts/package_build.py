#!/usr/bin/env python3
import argparse
import hashlib
import json
import shutil
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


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
    artifact_dir.mkdir(parents=True, exist_ok=False)
    files = []
    for source in sorted(build_dir.glob("*.bin")):
        destination = artifact_dir / source.name
        shutil.copy2(source, destination)
        files.append({
            "name": destination.name,
            "size": destination.stat().st_size,
            "sha256": sha256(destination),
        })
    if not files:
        raise SystemExit(f"no firmware binaries found in {build_dir}")

    manifest = {
        key: context[key]
        for key in (
            "schema_version",
            "build_timestamp",
            "deployment_name",
            "config_path",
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
    manifest["files"] = files
    (artifact_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    print(artifact_dir)


if __name__ == "__main__":
    main()
