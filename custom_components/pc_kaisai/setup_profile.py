"""Read the optional local setup profile for suggested form values."""

from collections.abc import Collection
import json
from pathlib import Path

from .const import ENTITY_ROLES
from .dashboard_view import parse_view_location

SETUP_PROFILE = "pc_kaisai_setup.json"
PRESET_FIELDS = ("heat_pump_preset", "boiler_preset")


def load_suggestions(path: Path, entity_ids: Collection[str]) -> dict[str, str]:
    """Offer only expected roles and entities currently present in this HA."""
    try:
        profile = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    if not isinstance(profile, dict):
        return {}

    suggestions = {}
    for role, domain in ENTITY_ROLES.items():
        value = profile.get(role)
        if isinstance(value, str) and value.startswith(f"{domain}.") and value in entity_ids:
            suggestions[role] = value
    for field in PRESET_FIELDS:
        value = profile.get(field)
        if isinstance(value, str) and value.strip():
            suggestions[field] = value
    view = profile.get("source_dashboard_view")
    if isinstance(view, str) and (not view.strip() or parse_view_location(view)):
        suggestions["source_dashboard_view"] = view
    return suggestions
