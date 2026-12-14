"""Configure the Home Assistant entities used by the heating controller."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import DEFAULTS, DOMAIN, ENTITY_ROLES, REQUIRED_ROLES


class PCConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up or reconfigure one controller."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        return await self._form("user", None, user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._form("reconfigure", self._get_reconfigure_entry(), user_input)

    async def _form(self, step, entry, user_input):
        errors = {}
        current = dict(entry.data) if entry else {}
        if user_input is not None:
            current = user_input
            if user_input["heat_pump_relay"] == user_input["boiler_relay"]:
                errors["boiler_relay"] = "duplicate_relay"
            if user_input["boiler_modulation"] == user_input["boiler_pump_modulation"]:
                errors["boiler_pump_modulation"] = "duplicate_modulation"
            thermostat = self.hass.states.get(user_input["thermostat"])
            presets = thermostat.attributes.get("preset_modes") if thermostat else None
            for key in ("heat_pump_preset", "boiler_preset"):
                name = user_input[key]
                if not name.strip() or (presets and name not in presets):
                    errors[key] = "unknown_preset"
            if not errors:
                if entry:
                    return self.async_update_reload_and_abort(entry, data=user_input)
                return self.async_create_entry(title="PC Kaisai", data=user_input)

        fields = {}
        for role, domain in ENTITY_ROLES.items():
            marker = vol.Required if role in REQUIRED_ROLES else vol.Optional
            fields[marker(role)] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain=domain)
            )
        for key in ("heat_pump_preset", "boiler_preset"):
            fields[vol.Required(key, default=DEFAULTS[key])] = selector.TextSelector()
        for key, minimum, maximum in (
            ("heat_pump_stop_w", 1, 1000),
            ("observation_timeout", 30, 3600),
            ("measurement_max_age", 5, 1800),
        ):
            fields[vol.Required(key, default=DEFAULTS[key])] = vol.All(
                vol.Coerce(int), vol.Range(min=minimum, max=maximum)
            )
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), current),
            errors=errors,
        )
