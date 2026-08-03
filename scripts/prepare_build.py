#!/usr/bin/env python3
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from addon_config import ConfigError, load_and_validate, render_header, render_platformio


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches" / "0001-add-room-server-extension-hooks.patch"
SOURCE = ROOT / "src"


def run(command, cwd=None, capture=False):
    print("+ " + " ".join(str(part) for part in command), file=sys.stderr)
    result = subprocess.run(
        [str(part) for part in command],
        cwd=cwd,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout.strip() if capture else ""


def normalize_git_url(value):
    return value.removesuffix(".git").rstrip("/").lower()


def git(upstream, *arguments, capture=False):
    return run(["git", "-C", upstream, *arguments], capture=capture)


def prepare_checkout(config, upstream):
    repository = config["meshcore"]["repository"]
    branch = config["meshcore"]["branch"]
    marker = upstream / ".git" / "meshcore-addons-managed"

    if not (upstream / ".git").is_dir():
        if upstream.exists() and any(upstream.iterdir()):
            raise ConfigError(f"refusing to replace non-Git directory: {upstream}")
        upstream.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--filter=blob:none", "--no-checkout", repository, upstream])
        marker.write_text("managed by meshcore-addons\n")
    elif not marker.exists():
        remote = git(upstream, "remote", "get-url", "origin", capture=True)
        status = git(upstream, "status", "--porcelain", capture=True)
        if normalize_git_url(remote) != normalize_git_url(repository) or status:
            raise ConfigError(
                f"existing checkout at {upstream} is not a clean matching MeshCore clone"
            )
        marker.write_text("adopted by meshcore-addons\n")

    remote = git(upstream, "remote", "get-url", "origin", capture=True)
    if normalize_git_url(remote) != normalize_git_url(repository):
        raise ConfigError(f"upstream origin is {remote}, expected {repository}")

    git(
        upstream,
        "fetch",
        "--prune",
        "origin",
        f"+refs/heads/{branch}:refs/remotes/origin/{branch}",
    )
    requested_commit = config["meshcore"]["commit"]
    if requested_commit:
        try:
            git(upstream, "cat-file", "-e", f"{requested_commit}^{{commit}}")
        except subprocess.CalledProcessError:
            git(upstream, "fetch", "origin", requested_commit)
        if subprocess.run(
            ["git", "-C", str(upstream), "merge-base", "--is-ancestor",
             requested_commit, f"origin/{branch}"]
        ).returncode != 0:
            raise ConfigError(
                f"pinned commit {requested_commit} is not part of origin/{branch}"
            )
        resolved_commit = requested_commit
    else:
        resolved_commit = git(upstream, "rev-parse", f"origin/{branch}", capture=True)

    git(upstream, "checkout", "--detach", "--force", resolved_commit)
    git(upstream, "reset", "--hard", resolved_commit)

    staged = upstream / "examples" / "simple_room_server" / "meshcore_addons"
    if staged.exists():
        shutil.rmtree(staged)
    local_ini = upstream / "platformio.local.ini"
    local_ini.unlink(missing_ok=True)

    git(upstream, "apply", "--check", PATCH)
    git(upstream, "apply", PATCH)
    return git(upstream, "rev-parse", "HEAD", capture=True)


def addon_state():
    commit = run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture=True)
    dirty = bool(run(["git", "-C", ROOT, "status", "--porcelain"], capture=True))
    return commit, dirty


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--timestamp", required=True)
    parser.add_argument("--context-out", required=True)
    args = parser.parse_args()

    try:
        config = load_and_validate(args.config)
        upstream = Path(args.upstream).resolve()
        resolved_commit = prepare_checkout(config, upstream)
    except (ConfigError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    staged = upstream / "examples" / "simple_room_server" / "meshcore_addons"
    shutil.copytree(SOURCE, staged)
    generated = staged / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    (generated / "AddonConfig.h").write_text(render_header(config))
    (upstream / "platformio.local.ini").write_text(render_platformio(config))

    addon_commit, addon_dirty = addon_state()
    patch_sha = hashlib.sha256(PATCH.read_bytes()).hexdigest()
    context = {
        "schema_version": 1,
        "build_timestamp": args.timestamp,
        "deployment_name": config["deployment_name"],
        "config_path": config["config_path"],
        "config_sha256": config["config_sha256"],
        "environment": config["platformio"]["environment"],
        "build_platform": config["platformio"]["build_platform"],
        "upload_port": config["platformio"]["upload_port"],
        "flash_size_bytes": config["platformio"]["flash_size_bytes"],
        "partition_table_offset": config["platformio"]["partition_table_offset"],
        "meshcore_repository": config["meshcore"]["repository"],
        "meshcore_branch": config["meshcore"]["branch"],
        "meshcore_requested_commit": config["meshcore"]["commit"],
        "meshcore_resolved_commit": resolved_commit,
        "addon_commit": addon_commit,
        "addon_dirty": addon_dirty,
        "patch_sha256": patch_sha,
        "upstream_dir": str(upstream),
        "artifact_dir": str(
            ROOT / "dist" / config["deployment_name"] / args.timestamp
        ),
        "backup_dir": str(
            ROOT / "backups" / config["deployment_name"] / args.timestamp
        ),
    }
    context_path = Path(args.context_out).resolve()
    context_path.parent.mkdir(parents=True, exist_ok=True)
    context_path.write_text(json.dumps(context, indent=2, sort_keys=True) + "\n")
    print(json.dumps(context, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
