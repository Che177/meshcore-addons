import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from addon_config import (
    ConfigError,
    load_and_validate,
    render_firmware_header,
    render_header,
    render_platformio,
)


class AddonConfigTests(unittest.TestCase):
    def setUp(self):
        self.default_path = ROOT / "config" / "default-room-server-deployment.json"
        self.default_data = json.loads(self.default_path.read_text())

    def write_config(self, data):
        temporary = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(data, temporary)
        temporary.close()
        self.addCleanup(Path(temporary.name).unlink, missing_ok=True)
        return Path(temporary.name)

    def test_default_configuration(self):
        config = load_and_validate(self.default_path)
        self.assertEqual(
            config["platformio"]["environment"],
            "Tbeam_SX1262_room_server-meshcore-addons",
        )
        self.assertEqual(config["gpio_expander"]["i2c_address"], 0x20)
        self.assertEqual(config["deployment_name"], "default")
        self.assertEqual(len(config["gpio_expander"]["door_inputs"]), 13)

    def test_empty_commit_follows_latest_release(self):
        data = copy.deepcopy(self.default_data)
        data["meshcore"]["commit"] = ""
        config = load_and_validate(self.write_config(data))
        self.assertEqual(config["meshcore"]["commit"], "")
        self.assertEqual(config["meshcore"]["release"], "latest")

    def test_legacy_config_retains_branch_selection(self):
        data = copy.deepcopy(self.default_data)
        del data["meshcore"]["release"]
        config = load_and_validate(self.write_config(data))
        self.assertEqual(config["meshcore"]["release"], "")

    def test_optional_commit_pin_is_preserved(self):
        data = copy.deepcopy(self.default_data)
        data["meshcore"]["commit"] = "a" * 40
        config = load_and_validate(self.write_config(data))
        self.assertEqual(config["meshcore"]["commit"], "a" * 40)

    def test_generated_header_declares_all_pins_and_door_table(self):
        header = render_header(load_and_validate(self.default_path))
        for bank in ("PA", "PB"):
            for index in range(7):
                self.assertIn(f"GPIO_{bank}{index}", header)
        self.assertNotIn("GPIO_PA7", header)
        self.assertNotIn("GPIO_PB7", header)
        self.assertIn("GPIO_EXPANDER_ADDRESS = 0x20", header)
        self.assertIn("{GPIO_PB1, \"GPIO_PB1\"", header)
        self.assertIn("{GPIO_PB2, \"GPIO_PB2\"", header)

    def test_platformio_debug_flag_is_independent(self):
        config = load_and_validate(self.default_path)
        generated = render_platformio(config)
        self.assertIn("-D ENABLE_ROOM_SERVER_EXTENSION=1", generated)
        self.assertIn("-D ENABLE_MCP23017_CONTACT_DEBUG=0", generated)
        self.assertIn("-include examples/simple_room_server/meshcore_addons/generated/FirmwareConfig.h", generated)
        self.assertNotIn("ADMIN_PASSWORD", generated)

        header = render_firmware_header(config)
        self.assertIn('#define ADMIN_PASSWORD "password"', header)

    def test_duplicate_input_pin_is_rejected(self):
        data = copy.deepcopy(self.default_data)
        data["gpio_expander"]["door_inputs"][0]["pin"] = "GPIO_PA0"
        with self.assertRaisesRegex(ConfigError, "distinct"):
            load_and_validate(self.write_config(data))

    def test_output_only_pin_is_rejected(self):
        data = copy.deepcopy(self.default_data)
        data["gpio_expander"]["door_inputs"][0]["pin"] = "GPIO_PA7"
        with self.assertRaisesRegex(ConfigError, "must be one of"):
            load_and_validate(self.write_config(data))

    def test_shifted_or_out_of_range_address_is_rejected(self):
        data = copy.deepcopy(self.default_data)
        data["gpio_expander"]["i2c_address"] = 0x40
        with self.assertRaisesRegex(ConfigError, "0x20"):
            load_and_validate(self.write_config(data))


if __name__ == "__main__":
    unittest.main()
