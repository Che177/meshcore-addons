#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from urllib.error import URLError
from urllib.request import Request, urlopen
from pathlib import Path

from addon_config import (
    ConfigError,
    load_and_validate,
    render_firmware_header,
    render_header,
    render_platformio,
)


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


def latest_release_tag(repository, prefix):
    match = re.fullmatch(r"https://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?", repository)
    if not match:
        raise ConfigError("latest release selection requires an HTTPS GitHub repository")
    owner, repo = match.groups()
    # GitHub's /latest endpoint can select the companion release instead.
    for page in range(1, 101):
        request = Request(
            f"https://api.github.com/repos/{owner}/{repo}/releases?per_page=100&page={page}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "meshcore-addons"},
        )
        try:
            with urlopen(request, timeout=30) as response:
                releases = json.load(response)
        except (URLError, ValueError) as exc:
            raise ConfigError(f"cannot resolve latest MeshCore release: {exc}") from exc
        if not isinstance(releases, list):
            raise ConfigError("unexpected GitHub releases response")
        for release in releases:
            if (not release.get("draft") and not release.get("prerelease")
                    and release.get("tag_name", "").startswith(prefix)):
                return release["tag_name"]
        if len(releases) < 100:
            break
    raise ConfigError(f"no stable MeshCore release matches {prefix!r}")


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

    requested_commit = config["meshcore"]["commit"]
    # Pin field builds so a new GitHub release cannot silently change firmware.
    # See "Updating to a newer MeshCore version" in how-to-build.md.
    if requested_commit:
        tag = config["meshcore"].get("tag")
        if tag:
            git(upstream, "fetch", "origin", f"+refs/tags/{tag}:refs/tags/{tag}")
            actual = git(upstream, "rev-parse", f"refs/tags/{tag}^{{commit}}", capture=True)
            if actual != requested_commit:
                raise ConfigError(f"{tag} resolves to {actual}, check meshcore.commit")
            config["meshcore"]["resolved_release"] = tag
        try:
            git(upstream, "cat-file", "-e", f"{requested_commit}^{{commit}}")
        except subprocess.CalledProcessError:
            git(upstream, "fetch", "origin", requested_commit)
        resolved_commit = requested_commit
    elif config["meshcore"]["release"] == "latest":
        tag = latest_release_tag(repository, config["meshcore"]["release_prefix"])
        git(upstream, "fetch", "origin", f"+refs/tags/{tag}:refs/tags/{tag}")
        resolved_commit = git(upstream, "rev-parse", f"refs/tags/{tag}^{{commit}}", capture=True)
        config["meshcore"]["resolved_release"] = tag
    else:
        git(
            upstream,
            "fetch",
            "--prune",
            "origin",
            f"+refs/heads/{branch}:refs/remotes/origin/{branch}",
        )
        resolved_commit = git(upstream, "rev-parse", f"origin/{branch}", capture=True)

    git(upstream, "checkout", "--detach", "--force", resolved_commit)
    git(upstream, "reset", "--hard", resolved_commit)

    staged = upstream / "examples" / "simple_room_server" / "meshcore_addons"
    if staged.exists():
        shutil.rmtree(staged)
    local_ini = upstream / "platformio.local.ini"
    local_ini.unlink(missing_ok=True)

    # Only setup and loop hooks belong in upstream main.cpp.
    try:
        git(upstream, "apply", "--check", PATCH)
        git(upstream, "apply", PATCH)
    except subprocess.CalledProcessError as exc:
        raise ConfigError("Room Server extension hooks incompatible with this release. "
                          "Restore the previous pin and ask a developer to review the patch.") from exc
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
    # Translate validated JSON into compile-time contact tables and private defaults.
    generated = staged / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    (generated / "AddonConfig.h").write_text(render_header(config))
    (generated / "FirmwareConfig.h").write_text(render_firmware_header(config))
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
        "meshcore_repository": config["meshcore"]["repository"],
        "meshcore_branch": config["meshcore"]["branch"],
        "meshcore_release": config["meshcore"]["release"],
        "meshcore_resolved_release": config["meshcore"].get("resolved_release", ""),
        "meshcore_requested_commit": config["meshcore"]["commit"],
        "meshcore_resolved_commit": resolved_commit,
        "addon_commit": addon_commit,
        "addon_dirty": addon_dirty,
        "patch_sha256": patch_sha,
        "upstream_dir": str(upstream),
        "artifact_dir": str(
            ROOT / "dist" / config["deployment_name"] / args.timestamp
        ),
    }
    context_path = Path(args.context_out).resolve()
    context_path.parent.mkdir(parents=True, exist_ok=True)
    context_path.write_text(json.dumps(context, indent=2, sort_keys=True) + "\n")
    print(json.dumps(context, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
