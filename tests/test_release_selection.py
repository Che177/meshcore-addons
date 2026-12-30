import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from addon_config import ConfigError
from prepare_build import latest_release_tag, prepare_checkout


class ReleaseSelectionTests(unittest.TestCase):
    @patch("prepare_build.urlopen")
    def test_selects_stable_room_server_release(self, request):
        request.return_value = io.StringIO(json.dumps([
            {"tag_name": "companion-v9"},
            {"tag_name": "room-server-v9-rc", "prerelease": True},
            {"tag_name": "room-server-v9-draft", "draft": True},
            {"tag_name": "room-server-v8"},
        ]))
        self.assertEqual(latest_release_tag("https://github.com/meshcore-dev/MeshCore.git", "room-server-v"), "room-server-v8")
        self.assertIn("/meshcore-dev/MeshCore/releases?", request.call_args.args[0].full_url)

    @patch("prepare_build.urlopen", side_effect=URLError("offline"))
    def test_lookup_failure_stops_build(self, request):
        with self.assertRaises(ConfigError):
            latest_release_tag("https://github.com/meshcore-dev/MeshCore.git", "room-server-v")

    @patch("prepare_build.urlopen", return_value=io.StringIO("[]"))
    def test_missing_release_stops_build(self, request):
        with self.assertRaises(ConfigError):
            latest_release_tag("https://github.com/meshcore-dev/MeshCore.git", "room-server-v")

    @patch("prepare_build.latest_release_tag", return_value="room-server-v8")
    @patch("prepare_build.git")
    def test_release_fetches_tag_and_records_resolution(self, git, latest):
        from tempfile import TemporaryDirectory
        repository = "https://github.com/meshcore-dev/MeshCore.git"
        config = {"meshcore": {"repository": repository, "branch": "dev",
                              "release": "latest", "release_prefix": "room-server-v", "commit": ""}}
        git.side_effect = lambda upstream, *args, **kw: repository if args[0] == "remote" else "a" * 40
        with TemporaryDirectory() as directory:
            upstream = Path(directory)
            (upstream / ".git").mkdir()
            (upstream / ".git" / "meshcore-addons-managed").touch()
            self.assertEqual(prepare_checkout(config, upstream), "a" * 40)
            git.assert_any_call(upstream, "fetch", "origin", "+refs/tags/room-server-v8:refs/tags/room-server-v8")
        self.assertEqual(config["meshcore"]["resolved_release"], "room-server-v8")

    @patch("prepare_build.latest_release_tag")
    @patch("prepare_build.git", return_value="resolved-sha")
    def test_pin_overrides_release_lookup(self, git, latest):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            upstream = Path(directory)
            (upstream / ".git").mkdir()
            (upstream / ".git" / "meshcore-addons-managed").touch()
            git.side_effect = lambda upstream, *args, **kw: "https://github.com/meshcore-dev/MeshCore.git" if args[0] == "remote" else "a" * 40
            prepare_checkout({"meshcore": {"repository": "https://github.com/meshcore-dev/MeshCore.git", "branch": "dev", "release": "latest", "commit": "a" * 40}}, upstream)
        latest.assert_not_called()

    @patch("prepare_build.git")
    def test_tag_mismatch_stops_before_checkout(self, git):
        from tempfile import TemporaryDirectory
        repository = "https://github.com/meshcore-dev/MeshCore.git"
        config = {"meshcore": {"repository": repository, "branch": "dev",
                              "tag": "room-server-v1.19.0", "commit": "a" * 40}}
        git.side_effect = [repository, "", "b" * 40]
        with TemporaryDirectory() as directory:
            upstream = Path(directory)
            (upstream / ".git").mkdir()
            (upstream / ".git" / "meshcore-addons-managed").touch()
            with self.assertRaisesRegex(ConfigError, "check meshcore.commit"):
                prepare_checkout(config, upstream)
