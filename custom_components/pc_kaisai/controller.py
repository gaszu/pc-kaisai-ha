"""Serialized heating-source changeover with live readback and no startup writes."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import logging
from math import isfinite
from time import time
from typing import Protocol

from .const import BOILER, HEAT_PUMP, RELAY_ROLES, SOURCES

_LOGGER = logging.getLogger(__name__)
SWITCH_STATES = ("on", "off")


@dataclass(frozen=True)
class Measurement:
    """An observation, with the time Home Assistant last received it."""

    value: str
    unit: str | None = None
    reported: float = 0.0

    def number(self, kind: str) -> float | None:
        """Return a finite value in watts, percent or hertz."""
        scales = {"power": {"W": 1, "kW": 1000}, "percent": {"%": 1}, "hz": {"Hz": 1}}
        scale = scales[kind].get(self.unit)
        try:
            number = float(self.value)
        except (TypeError, ValueError):
            return None
        if scale is None or not isfinite(number):
            return None
        return number * scale


class Hardware(Protocol):
    """Minimum interface for the controller and its simulation."""

    def read(self, role: str) -> Measurement: ...

    def preset(self) -> str | None: ...

    def presets(self) -> tuple[str, ...]: ...

    async def set_preset(self, preset: str) -> None: ...

    async def set_relay(self, source: str, enabled: bool) -> None: ...


class Controller:
    """Apply the newest requested source, serializing all physical commands."""

    def __init__(
        self,
        hardware: Hardware,
        config: Mapping,
        notify: Callable[[], None],
        clock: Callable[[], float] = time,
        check_interval: float = 15,
    ) -> None:
        self.hardware = hardware
        self.config = config
        self.notify = notify
        self.clock = clock
        self.check_interval = check_interval
        self.requested = self.active_source
        self.phase = "idle"
        self.reason: str | None = None
        self.started: float | None = None
        self._wake = asyncio.Event()
        self._revision = 0
        self._closed = False
        self._task: asyncio.Task | None = None

    @property
    def active_source(self) -> str | None:
        """An active source is a confirmed, mutually exclusive relay state."""
        pump = self.hardware.read(RELAY_ROLES[HEAT_PUMP]).value
        boiler = self.hardware.read(RELAY_ROLES[BOILER]).value
        if pump == "on" and boiler == "off":
            return HEAT_PUMP
        if boiler == "on" and pump == "off":
            return BOILER
        return None

    @property
    def busy(self) -> bool:
        return bool(self._task and not self._task.done() and not self._closed)

    def request(self, source: str) -> None:
        """Queue the latest selection without canceling a service already in flight."""
        if source not in SOURCES or self._closed:
            raise ValueError("Invalid source or stopped controller")
        if self.busy and source == self.requested:
            return

        self.requested = source
        self._revision += 1
        self.started = self.clock()
        self._wake.set()
        if not self.busy:
            self._task = asyncio.create_task(self._run(), name="pc_kaisai_changeover")
        self.phase, self.reason = "checking", None
        self.notify()

    async def close(self) -> None:
        """Stop waiting and let any in-flight call finish before unloading."""
        self._closed = True
        self._wake.set()
        if self._task:
            await self._task

    def _set_phase(self, phase: str, reason: str | None = None) -> None:
        if (phase, reason) != (self.phase, self.reason):
            self.phase, self.reason = phase, reason
            self.notify()

    def _current(self, revision: int) -> bool:
        return revision == self._revision and not self._closed

    async def _run(self) -> None:
        try:
            while not self._closed:
                revision = self._revision
                source = self.requested
                self._wake.clear()
                try:
                    await self._change(source, revision)
                except TimeoutError:
                    if self._current(revision):
                        self._set_phase("blocked", "service_timeout")
                except Exception:
                    if self._current(revision):
                        self._set_phase("blocked", "service_failed")
                    _LOGGER.exception("PC Kaisai could not complete a Home Assistant action")
                if revision == self._revision:
                    return
        finally:
            self._task = None
            self.notify()

    async def _change(self, source: str, revision: int) -> None:
        if self.active_source == source:
            self._set_phase("ready")
            return

        other = BOILER if source == HEAT_PUMP else HEAT_PUMP
        preset_key = "heat_pump_preset" if source == HEAT_PUMP else "boiler_preset"
        target_preset = self.config[preset_key]
        if not self._relays_known():
            self._set_phase("blocked", "relays_missing")
            return
        if target_preset not in self.hardware.presets():
            self._set_phase("blocked", "preset_missing")
            return
        if not self._measurements_available(source):
            self._set_phase("blocked", "measurements_missing")
            return

        self._set_phase("stopping")
        async with asyncio.timeout(30):
            await self.hardware.set_relay(other, False)
        if not self._current(revision):
            return

        async with asyncio.timeout(30):
            await self.hardware.set_preset(target_preset)
        if not self._current(revision):
            return

        # A stopped burner alone is insufficient. Both CT200 reports must be
        # newer than the commands; a prior zero must not count as a new coast-down.
        cutoff = self.clock()
        self._set_phase("waiting")
        ready = await self._wait(
            revision,
            self.config["observation_timeout"],
            lambda: self._relay_off(other)
            and self._relays_known()
            and self.hardware.preset() == target_preset
            and self._opposite_stopped(source, cutoff),
        )
        if not self._current(revision):
            return
        if not ready:
            self._set_phase("blocked", "stop_not_confirmed")
            return

        self._set_phase("starting")
        async with asyncio.timeout(30):
            await self.hardware.set_relay(source, True)
        confirmed = await self._wait(revision, 45, lambda: self.active_source == source)
        if self._current(revision):
            self._set_phase("ready" if confirmed else "blocked",
                            None if confirmed else "start_not_confirmed")

    def _relays_known(self) -> bool:
        return all(self.hardware.read(role).value in SWITCH_STATES for role in RELAY_ROLES.values())

    def _relay_off(self, source: str) -> bool:
        return self.hardware.read(RELAY_ROLES[source]).value == "off"

    def _measurements_available(self, destination: str) -> bool:
        return all(self._fresh(role, kind) is not None
                   for role, kind in self._required_measurements(destination))

    def _opposite_stopped(self, destination: str, cutoff: float) -> bool:
        values = [self._fresh(role, kind, cutoff)
                  for role, kind in self._required_measurements(destination)]
        if any(value is None for value in values):
            return False
        if destination == HEAT_PUMP:
            return values == [0, 0]
        power = values[0]
        return power is not None and 0 <= power < self.config["heat_pump_stop_w"]

    def _fresh(self, role: str, kind: str, cutoff: float = 0) -> float | None:
        datum = self.hardware.read(role)
        age = self.clock() - datum.reported
        if datum.reported <= cutoff or not 0 <= age <= self.config["measurement_max_age"]:
            return None
        return datum.number(kind)

    @staticmethod
    def _required_measurements(destination: str) -> tuple[tuple[str, str], ...]:
        if destination == HEAT_PUMP:
            return (("boiler_modulation", "percent"), ("boiler_pump_modulation", "percent"))
        return (("heat_pump_power", "power"),)

    async def _wait(self, revision: int, timeout: float, condition: Callable[[], bool]) -> bool:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while self._current(revision):
            if condition():
                return True
            remaining = deadline - loop.time()
            if remaining <= 0:
                return False
            try:
                # A new request wakes the wait immediately, while periodic checks
                # also see fresh same-value reports without relying on state_changed.
                await asyncio.wait_for(self._wake.wait(), min(remaining, self.check_interval))
            except TimeoutError:
                continue
        return False
