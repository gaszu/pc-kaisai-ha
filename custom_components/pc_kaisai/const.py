"""Shared integration identifiers and configuration."""

DOMAIN = "pc_kaisai"
PANEL_PATH = "pc-kaisai-control"
STATIC_PATH = "/pc_kaisai_static"
PANEL_MODULE = "pc-kaisai-panel"

HEAT_PUMP = "heat_pump"
BOILER = "gas_boiler"
SOURCES = (HEAT_PUMP, BOILER)

ENTITY_ROLES = {
    "heat_pump_relay": "switch",
    "boiler_relay": "switch",
    "thermostat": "climate",
    "heat_pump_power": "sensor",
    "boiler_modulation": "sensor",
    "boiler_pump_modulation": "sensor",
    "boiler_power": "sensor",
    "compressor_frequency": "sensor",
    "heat_pump_mode": "sensor",
    "outdoor_temperature": "sensor",
    "supply_temperature": "sensor",
    "return_temperature": "sensor",
    "heat_pump_energy": "sensor",
}
REQUIRED_ROLES = tuple(ENTITY_ROLES)[:6]
RELAY_ROLES = {HEAT_PUMP: "heat_pump_relay", BOILER: "boiler_relay"}
DEFAULTS = {
    "heat_pump_preset": "Program10p",
    "boiler_preset": "Pokój tv",
    "heat_pump_stop_w": 25,
    "observation_timeout": 900,
    "measurement_max_age": 180,
}
