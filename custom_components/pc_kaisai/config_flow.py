"""Configure the Home Assistant entities used by the heating controller."""

from pathlib import Path

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import DEFAULTS, DOMAIN, ENTITY_ROLES, PANEL_PATH, REQUIRED_ROLES
from .dashboard_view import DEFAULT_SOURCE_VIEW, parse_view_location
from .setup_profile import PRESET_FIELDS, SETUP_PROFILE, load_suggestions


class PCConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up or reconfigure one controller."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        suggestions = {}
        if user_input is None:
            # Keep site-specific entity IDs local. The profile only seeds the
            # first form and cannot update a saved entry or send a command.
            suggestions = await self.hass.async_add_executor_job(
                load_suggestions,
                Path(self.hass.config.path(SETUP_PROFILE)),
                set(self.hass.states.async_entity_ids()),
            )
        return await self._form("user", None, user_input, suggestions)

    async def async_step_reconfigure(self, user_input=None):
        return await self._form("reconfigure", self._get_reconfigure_entry(), user_input)

    async def _form(self, step, entry, user_input, suggestions=None):
        errors = {}
        current = dict(entry.data) if entry else (suggestions or {})
        if user_input is not None:
            current = user_input
            location = user_input.get("source_dashboard_view", DEFAULT_SOURCE_VIEW)
            if location.strip():
                parsed = parse_view_location(location)
                if parsed is None or parsed[0] == PANEL_PATH:
                    errors["source_dashboard_view"] = "invalid_view_path"
            if user_input["heat_pump_relay"] == user_input["boiler_relay"]:
                errors["boiler_relay"] = "duplicate_relay"
            if user_input["boiler_modulation"] == user_input["boiler_pump_modulation"]:
                errors["boiler_pump_modulation"] = "duplicate_modulation"
            thermostat = self.hass.states.get(user_input["thermostat"])
            presets = thermostat.attributes.get("preset_modes") if thermostat else None
            for key in PRESET_FIELDS:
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
        for key in PRESET_FIELDS:
            fields[vol.Required(key, default=DEFAULTS[key])] = selector.TextSelector()
        fields[vol.Optional("source_dashboard_view", default=DEFAULT_SOURCE_VIEW)] = (
            selector.TextSelector()
        )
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
