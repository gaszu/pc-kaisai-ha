"""Read existing Home Assistant entities and publish integration status."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .const import ENTITY_ROLES, RELAY_ROLES
from .controller import Controller, Measurement


class Runtime:
    def __init__(self, hass: HomeAssistant, config: Mapping) -> None:
        self.hass = hass
        self.config = config
        self._listeners: set[Callable[[], None]] = set()
        self.controller = Controller(self, config, self.changed)
        entities = {config[role] for role in ENTITY_ROLES if config.get(role)}
        self._unsubscribe = async_track_state_change_event(hass, entities, self.changed)

    @callback
    def changed(self, _event=None) -> None:
        for listener in tuple(self._listeners):
            listener()

    @callback
    def subscribe(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def _state(self, role):
        entity_id = self.config.get(role)
        return self.hass.states.get(entity_id) if entity_id else None

    def read(self, role: str) -> Measurement:
        if state := self._state(role):
            return Measurement(
                value=state.state,
                unit=state.attributes.get("unit_of_measurement"),
                reported=state.last_reported.timestamp(),
            )
        return Measurement("unavailable")

    def preset(self) -> str | None:
        if state := self._state("thermostat"):
            return state.attributes.get("preset_mode")
        return None

    def presets(self) -> tuple[str, ...]:
        if state := self._state("thermostat"):
            if state.state not in ("unknown", "unavailable"):
                return tuple(state.attributes.get("preset_modes") or ())
        return ()

    async def set_preset(self, preset: str) -> None:
        await self.hass.services.async_call(
            "climate", "set_preset_mode",
            {"entity_id": self.config["thermostat"], "preset_mode": preset},
            blocking=True,
        )

    async def set_relay(self, source: str, enabled: bool) -> None:
        await self.hass.services.async_call(
            "switch", "turn_on" if enabled else "turn_off",
            {"entity_id": self.config[RELAY_ROLES[source]]},
            blocking=True,
        )

    def status(self) -> dict:
        return {
            "requested": self.controller.requested,
            "active": self.controller.active_source,
            "phase": self.controller.phase,
            "reason": self.controller.reason,
            "busy": self.controller.busy,
            "started": self.controller.started,
            "heat_pump_stop_w": self.config["heat_pump_stop_w"],
            "measurement_max_age": self.config["measurement_max_age"],
            "preset": self.preset(),
            "entities": {role: self.config[role] for role in ENTITY_ROLES if self.config.get(role)},
            "readings": {
                role: asdict(self.read(role))
                for role in ENTITY_ROLES
                if role != "thermostat" and self.config.get(role)
            },
        }

    async def close(self) -> None:
        self._unsubscribe()
        await self.controller.close()
        self._listeners.clear()
