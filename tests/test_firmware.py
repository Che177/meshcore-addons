import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from addon_config import load_and_validate, render_header, render_platformio
from package_build import ota_capacity


class FirmwareTests(unittest.TestCase):
    def test_contacts(self):
        config = load_and_validate(ROOT / "config/default-room-server-deployment.json")
        with tempfile.TemporaryDirectory() as temp:
            generated = Path(temp) / "generated"
            generated.mkdir()
            (generated / "AddonConfig.h").write_text(render_header(config))
            exe = Path(temp) / "contacts"
            subprocess.run(["g++", "-std=c++17", "-Itests/host", "-I", temp,
                            "src/RoomServerAddon.cpp", "src/Mcp23017.cpp",
                            "tests/host/contacts.cpp", "-o", exe], cwd=ROOT, check=True)
            subprocess.run([exe], check=True)

    def test_server_settings(self):
        ini = render_platformio(load_and_validate(ROOT / "config/default-room-server-deployment.json"))
        self.assertIn("-I src/helpers/ui/server", ini)
        self.assertIn("${env:Tbeam_SX1262_room_server.build_src_filter}", ini)

    def test_slot_capacity(self):
        def slot(index, size):
            return struct.pack("<HBBII20x", 0x50AA, 0, index, 0, size)
        with self.assertRaises(SystemExit):
            ota_capacity(slot(16, 4096))
        self.assertEqual(ota_capacity(slot(16, 8192) + slot(17, 4096)), 4096)
