"""Verify that the projected view preserves the local dashboard's cards."""

from copy import deepcopy
import importlib
from pathlib import Path
import sys
from types import ModuleType
import unittest


package = ModuleType("pc_kaisai_dashboard_under_test")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "pc_kaisai")]
sys.modules[package.__name__] = package
view_logic = importlib.import_module(f"{package.__name__}.dashboard_view")


class DashboardViewTests(unittest.TestCase):
    def test_only_local_dashboard_paths_are_accepted(self):
        self.assertEqual(
            view_logic.parse_view_location(" /lovelace/pc-kaisai "),
            ("lovelace", "pc-kaisai"),
        )
        for value in ("https://other.invalid/lovelace/pc-kaisai", "//other.invalid/test", "a/../b", "a/b?x=1"):
            self.assertIsNone(view_logic.parse_view_location(value))

    def test_replaces_known_controller_and_preserves_every_other_card(self):
        relays = {"switch.pump_relay", "switch.boiler_relay"}
        legacy_status = {"type": "markdown", "content": "switch.pump_relay · switch.boiler_relay"}
        reading = {"type": "custom:mushroom-template-card", "entity": "sensor.pump_power"}
        diagram = {"type": "picture-elements", "image": "/local/heating.png", "elements": []}
        chart = {"type": "custom:apexcharts-card", "series": [{"entity": "sensor.pump_power"}]}
        source = {
            "views": [
                {"path": "unrelated", "cards": []},
                {
                    "path": "pc-kaisai", "type": "sections", "theme": "local-theme",
                    "sections": [
                        {"type": "grid", "cards": [
                            legacy_status,
                            {"type": "grid", "cards": [
                                {"type": "button", "entity": "switch.pump_relay"},
                                {"type": "button", "entity": "switch.boiler_relay"},
                                reading,
                            ]},
                            diagram,
                        ]},
                        {"type": "grid", "cards": [chart]},
                    ],
                },
            ],
        }
        backup = deepcopy(source)
        view = view_logic.project_view(source, "pc-kaisai", relays)
        self.assertEqual(view["theme"], "local-theme")
        self.assertEqual(view["sections"][0]["cards"], [
            view_logic.CONTROL_CARD, {"type": "grid", "cards": [reading]}, diagram,
        ])
        self.assertEqual(view["sections"][1]["cards"], [chart])
        self.assertEqual(source, backup)

    def test_does_not_remove_unrelated_or_unrecognized_cards(self):
        chart = {"type": "history-graph", "entities": ["sensor.cop"]}
        status = {"type": "markdown", "content": "Read-only note"}
        grid = {"type": "grid", "cards": [
            {"type": "button", "entity": "switch.pump_relay"},
            {"type": "button", "entity": "switch.boiler_relay"},
        ]}
        relays = {"switch.pump_relay", "switch.boiler_relay"}
        source = {"views": [{"path": "present", "type": "sections", "sections": [
            {"type": "grid", "cards": [status, grid, chart]},
        ]}]}
        view = view_logic.project_view(source, "present", relays)
        self.assertEqual(view["sections"][0]["cards"], [view_logic.CONTROL_CARD, status, grid, chart])
        self.assertIsNone(view_logic.project_view(source, "missing", relays))

    def test_keeps_a_panel_view_as_one_card(self):
        existing = {"type": "picture-elements", "image": "/local/scheme.png"}
        view = view_logic.project_view(
            {"views": [{"path": "heating", "type": "panel", "cards": [existing]}]},
            "heating",
            set(),
        )
        self.assertEqual(view["cards"], [
            {"type": "vertical-stack", "cards": [view_logic.CONTROL_CARD, existing]},
        ])
