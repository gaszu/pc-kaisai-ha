"""Home Assistant entry points for the PC Kaisai controller."""

from collections.abc import Callable
from pathlib import Path

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized

from .const import DEFAULTS, DOMAIN, PANEL_MODULE, PANEL_PATH, SOURCES, STATIC_PATH
from .dashboard import register_dashboard
from .runtime import Runtime

PANEL_URL = f"{STATIC_PATH}/panel.js?v=0.2.1"


class Hub:
    """Keep panel subscriptions alive across reconfiguration."""

    runtime: Runtime | None = None

    def __init__(self) -> None:
        self.listeners = set()
        self.entry_id: str | None = None
        self.remove_dashboard: Callable[[], None] | None = None

    @callback
    def snapshot(self):
        return {"configured": False} if self.runtime is None else {
            "configured": True, "entry_id": self.entry_id, **self.runtime.status()
        }

    @callback
    def changed(self):
        snapshot = self.snapshot()
        for listener in tuple(self.listeners):
            listener(snapshot)


async def async_setup(hass: HomeAssistant, _config: dict) -> bool:
    """Register APIs once during Home Assistant startup."""
    hass.data[DOMAIN] = Hub()
    await hass.http.async_register_static_paths([
        StaticPathConfig(STATIC_PATH, str(Path(__file__).parent / "frontend"), False)
    ])
    websocket_api.async_register_command(hass, _watch)
    websocket_api.async_register_command(hass, _select)

    async def select_source(call: ServiceCall) -> None:
        user_id = call.context.user_id
        if user_id:
            user = await hass.auth.async_get_user(user_id)
            if not user or not user.is_admin:
                raise Unauthorized()
        _request(hass, call.data["source"])

    hass.services.async_register(
        DOMAIN, "select_source", select_source,
        schema=vol.Schema({vol.Required("source"): vol.In(SOURCES)}),
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Read the entry and attach the panel without changing a relay or preset."""
    hub = hass.data[DOMAIN]
    runtime = Runtime(hass, {**DEFAULTS, **entry.data})
    try:
        hub.remove_dashboard = await register_dashboard(hass, runtime.config, PANEL_URL)
        if hub.remove_dashboard is None:
            await panel_custom.async_register_panel(
                hass,
                frontend_url_path=PANEL_PATH,
                webcomponent_name=PANEL_MODULE,
                sidebar_title="PC Kaisai",
                sidebar_icon="mdi:heat-pump",
                module_url=PANEL_URL,
                require_admin=True,
            )
    except Exception:
        await runtime.close()
        raise
    hub.runtime = runtime
    hub.entry_id = entry.entry_id
    runtime.subscribe(hub.changed)
    hub.changed()
    return True


async def async_unload_entry(hass: HomeAssistant, _entry: ConfigEntry) -> bool:
    """Stop changeover before detaching its runtime."""
    hub = hass.data[DOMAIN]
    if hub.runtime:
        await hub.runtime.close()
    hub.runtime = None
    hub.entry_id = None
    hub.changed()
    if hub.remove_dashboard:
        hub.remove_dashboard()
        hub.remove_dashboard = None
    frontend.async_remove_panel(hass, PANEL_PATH)
    return True


@callback
def _request(hass: HomeAssistant, source: str) -> None:
    runtime = hass.data[DOMAIN].runtime
    if runtime is None:
        raise HomeAssistantError("Skonfiguruj integrację PC Kaisai.")
    runtime.controller.request(source)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/watch"})
@websocket_api.require_admin
@callback
def _watch(hass, connection, msg):
    hub = hass.data[DOMAIN]
    msg_id = msg["id"]

    def send(snapshot):
        connection.send_message(websocket_api.event_message(msg_id, snapshot))

    hub.listeners.add(send)
    connection.subscriptions[msg_id] = lambda: hub.listeners.discard(send)
    connection.send_result(msg_id)
    send(hub.snapshot())


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/select",
    vol.Required("source"): vol.In(SOURCES),
})
@websocket_api.require_admin
@callback
def _select(hass, connection, msg):
    try:
        _request(hass, msg["source"])
    except HomeAssistantError as error:
        connection.send_error(msg["id"], "not_configured", str(error))
        return
    connection.send_result(msg["id"])
