"""Verify changeover with simulated Home Assistant readbacks and service calls."""

import asyncio
import importlib
from pathlib import Path
import sys
from types import ModuleType
import unittest


# Import just the real controller without importing Home Assistant entry points.
package = ModuleType("pc_kaisai_under_test")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "pc_kaisai")]
sys.modules[package.__name__] = package
logic = importlib.import_module(f"{package.__name__}.controller")
const = importlib.import_module(f"{package.__name__}.const")


class SimulatedHardware:
    def __init__(self):
        self.now = 10_000.0
        self.calls = []
        self.states = {}
        self.current_preset = const.DEFAULTS["boiler_preset"]
        self.report("heat_pump_relay", "off")
        self.report("boiler_relay", "on")
        self.report("boiler_modulation", 35, "%")
        self.report("boiler_pump_modulation", 47, "%")
        self.report("heat_pump_power", 0.015, "kW")

    def report(self, role, value, unit=None):
        self.states[role] = logic.Measurement(str(value), unit, self.now)

    def read(self, role):
        return self.states[role]

    def preset(self):
        return self.current_preset

    def presets(self):
        return (const.DEFAULTS["heat_pump_preset"], const.DEFAULTS["boiler_preset"])

    async def set_preset(self, preset):
        self.calls.append(("preset", preset))
        self.current_preset = preset

    async def set_relay(self, source, enabled):
        self.calls.append(("relay", source, enabled))
        self.report(const.RELAY_ROLES[source], "on" if enabled else "off")


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hardware = SimulatedHardware()
        self.config = {**const.DEFAULTS, "observation_timeout": 0.09}
        self.controller = logic.Controller(
            self.hardware, self.config, lambda: None, lambda: self.hardware.now, 0.005
        )
        self.addAsyncCleanup(self.controller.close)

    async def wait_for(self, condition):
        async with asyncio.timeout(1):
            while not condition():
                await asyncio.sleep(0.001)

    async def start_wait(self, source):
        self.controller.request(source)
        await self.wait_for(lambda: self.controller.phase == "waiting")

    async def wait_finished(self):
        await self.wait_for(lambda: not self.controller.busy)

    async def test_no_startup_or_same_source_commands(self):
        self.assertEqual(self.controller.active_source, const.BOILER)
        self.assertEqual(self.hardware.calls, [])
        self.controller.request(const.BOILER)
        await self.wait_finished()
        self.assertEqual(self.hardware.calls, [])

    async def test_burner_zero_alone_does_not_start_pump(self):
        await self.start_wait(const.HEAT_PUMP)
        self.hardware.now += 1
        self.hardware.report("boiler_modulation", 0, "%")
        await asyncio.sleep(0.012)
        self.assertEqual(self.hardware.calls, [
            ("relay", const.BOILER, False),
            ("preset", const.DEFAULTS["heat_pump_preset"]),
        ])
        self.hardware.report("boiler_pump_modulation", 0, "%")
        await self.wait_finished()
        self.assertEqual(self.hardware.calls[-1], ("relay", const.HEAT_PUMP, True))
        self.assertEqual(self.controller.active_source, const.HEAT_PUMP)

    async def test_old_zeros_need_to_be_reported_again(self):
        self.hardware.report("boiler_modulation", 0, "%")
        self.hardware.report("boiler_pump_modulation", 0, "%")
        await self.start_wait(const.HEAT_PUMP)
        await self.wait_finished()
        self.assertEqual(self.controller.reason, "stop_not_confirmed")
        self.assertEqual(self.controller.active_source, None)

    async def test_same_value_new_reports_can_complete_changeover(self):
        self.hardware.report("boiler_modulation", 0, "%")
        self.hardware.report("boiler_pump_modulation", 0, "%")
        await self.start_wait(const.HEAT_PUMP)
        self.hardware.now += 1
        self.hardware.report("boiler_modulation", 0, "%")
        self.hardware.report("boiler_pump_modulation", 0, "%")
        await self.wait_finished()
        self.assertEqual(self.controller.active_source, const.HEAT_PUMP)

    async def test_boiler_waits_for_power_strictly_below_threshold(self):
        self.hardware.report("heat_pump_relay", "on")
        self.hardware.report("boiler_relay", "off")
        await self.start_wait(const.BOILER)
        self.hardware.now += 1
        self.hardware.report("heat_pump_power", 0.025, "kW")
        await asyncio.sleep(0.012)
        self.assertEqual(self.controller.phase, "waiting")
        self.hardware.report("heat_pump_power", 24.9, "W")
        await self.wait_finished()
        self.assertEqual(self.hardware.calls[-1], ("relay", const.BOILER, True))
        self.assertEqual(self.controller.active_source, const.BOILER)

    async def test_invalid_measurement_leaves_running_source_unchanged(self):
        self.hardware.report("boiler_pump_modulation", "NaN", "%")
        self.controller.request(const.HEAT_PUMP)
        await self.wait_finished()
        self.assertEqual(self.controller.reason, "measurements_missing")
        self.assertEqual(self.hardware.calls, [])

    async def test_stale_measurement_prevents_stopping_source(self):
        self.hardware.now += 181
        self.controller.request(const.HEAT_PUMP)
        await self.wait_finished()
        self.assertEqual(self.controller.reason, "measurements_missing")
        self.assertEqual(self.hardware.calls, [])

    async def test_new_request_preempts_wait_but_repeat_keeps_start_time(self):
        await self.start_wait(const.HEAT_PUMP)
        started = self.controller.started
        self.hardware.now += 1
        self.controller.request(const.HEAT_PUMP)
        self.assertEqual(self.controller.started, started)
        self.controller.request(const.BOILER)
        await self.wait_for(lambda: self.hardware.calls[-1] == ("preset", self.hardware.presets()[1]))
        self.hardware.now += 1
        self.hardware.report("heat_pump_power", 0.015, "kW")
        await self.wait_finished()
        self.assertEqual(self.controller.active_source, const.BOILER)
        self.assertNotIn(("relay", const.HEAT_PUMP, True), self.hardware.calls)
