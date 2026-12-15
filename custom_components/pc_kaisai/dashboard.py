"""Serve a read-only Lovelace projection from the integration's sidebar route."""

from homeassistant.components import frontend
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_YAML
from homeassistant.components.lovelace.dashboard import LovelaceConfig
from homeassistant.const import EVENT_LOVELACE_UPDATED
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.json import json_bytes, json_fragment

from .const import DOMAIN, PANEL_PATH, RELAY_ROLES
from .dashboard_view import CONTROL_CARD, DEFAULT_SOURCE_VIEW, parse_view_location, project_view


class PCViewDashboard(LovelaceConfig):
    """Let Lovelace render the source's native and installed custom cards."""

    @property
    def mode(self) -> str:
        # Lovelace treats YAML views as read-only. This provider never saves a dashboard.
        return MODE_YAML

    def __init__(self, hass: HomeAssistant, source_path: str, view_path: str, relays: set[str]):
        super().__init__(hass, PANEL_PATH, {"require_admin": True})
        self.source_path = source_path
        self.view_path = view_path
        self.relays = relays

    def _source(self) -> LovelaceConfig | None:
        dashboards = self.hass.data[LOVELACE_DATA].dashboards
        source = dashboards.get(self.source_path)
        if source is None and self.source_path == "lovelace":
            # Older HA releases stored the default dashboard under the None key.
            return dashboards.get(None)
        return source

    async def source_view(self, force: bool) -> dict | None:
        if source := self._source():
            try:
                config = await source.async_load(force)
            except (HomeAssistantError, OSError):
                return None
            return project_view(config, self.view_path, self.relays)
        return None

    async def async_get_info(self) -> dict:
        return {"mode": self.mode, "views": 1}

    async def async_load(self, force: bool) -> dict:
        view = await self.source_view(force)
        if view is None:
            view = {
                "title": "PC Kaisai",
                "path": self.view_path,
                "type": "panel",
                "cards": [{
                    "type": "vertical-stack",
                    "cards": [
                        CONTROL_CARD,
                        {"type": "markdown", "content": "Widok instalacji jest niedostępny."},
                    ],
                }],
            }
        return {"title": "PC Kaisai", "views": [view]}

    async def async_json(self, force: bool) -> json_fragment:
        return json_fragment(json_bytes(await self.async_load(force)))

    @callback
    def source_changed(self, event) -> None:
        source_route = event.data.get("url_path")
        if source_route == self.source_path or (source_route is None and self.source_path == "lovelace"):
            self._config_updated()


async def register_dashboard(hass: HomeAssistant, config: dict, module_url: str):
    """Register a native view when the locally selected dashboard view exists."""
    location = parse_view_location(config.get("source_dashboard_view", DEFAULT_SOURCE_VIEW))
    dashboards = hass.data[LOVELACE_DATA].dashboards
    if not location or location[0] == PANEL_PATH or PANEL_PATH in dashboards:
        return None
    dashboard = PCViewDashboard(
        hass, *location, {config[role] for role in RELAY_ROLES.values()}
    )
    if await dashboard.source_view(False) is None:
        return None

    frontend.add_extra_js_url(hass, module_url)
    dashboards[PANEL_PATH] = dashboard
    try:
        frontend.async_register_built_in_panel(
            hass, "lovelace", frontend_url_path=PANEL_PATH, sidebar_title="PC Kaisai",
            sidebar_icon="mdi:heat-pump", require_admin=True, config_panel_domain=DOMAIN,
            config={"mode": dashboard.mode},
        )
    except Exception:
        dashboards.pop(PANEL_PATH, None)
        frontend.remove_extra_js_url(hass, module_url)
        raise
    unsubscribe = hass.bus.async_listen(EVENT_LOVELACE_UPDATED, dashboard.source_changed)

    def remove_dashboard():
        unsubscribe()
        dashboards.pop(PANEL_PATH, None)
        frontend.remove_extra_js_url(hass, module_url)

    return remove_dashboard
