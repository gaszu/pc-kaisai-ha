"""Verify that the setup profile only offers local, recognized fields."""

import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest


package = ModuleType("pc_kaisai_profile_under_test")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "pc_kaisai")]
sys.modules[package.__name__] = package
profile = importlib.import_module(f"{package.__name__}.setup_profile")


class SetupProfileTests(unittest.TestCase):
    def test_only_known_existing_entities_and_presets_are_suggested(self):
        data = {
            "heat_pump_relay": "switch.pump_relay",
            "boiler_relay": "switch.missing",
            "heat_pump_power": "switch.wrong_domain",
            "boiler_modulation": 7,
            "heat_pump_preset": "Eco",
            "boiler_preset": " ",
            "heat_pump_stop_w": 999,
        }
        with TemporaryDirectory() as directory:
            path = Path(directory) / profile.SETUP_PROFILE
            path.write_text(json.dumps(data), encoding="utf-8-sig")
            suggestions = profile.load_suggestions(
                path, {"switch.pump_relay", "switch.wrong_domain"}
            )
        self.assertEqual(suggestions, {"heat_pump_relay": "switch.pump_relay",
                                      "heat_pump_preset": "Eco"})

    def test_absent_or_invalid_profile_preserves_manual_configuration(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / profile.SETUP_PROFILE
            self.assertEqual(profile.load_suggestions(path, set()), {})
            path.write_text("{", encoding="utf-8")
            self.assertEqual(profile.load_suggestions(path, set()), {})
