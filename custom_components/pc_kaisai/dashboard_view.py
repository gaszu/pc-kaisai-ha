"""Project one local Lovelace view without writing to its dashboard."""

from copy import deepcopy
import re

CONTROL_CARD = {"type": "custom:pc-kaisai-control-card", "grid_options": {"columns": "full"}}
DEFAULT_SOURCE_VIEW = "lovelace/pc-kaisai"
_VIEW_LOCATION = re.compile(r"[a-z0-9][a-z0-9_-]*/[a-z0-9][a-z0-9_-]*")


def parse_view_location(value: str) -> tuple[str, str] | None:
    """Accept an internal dashboard and view path, with an optional leading slash."""
    location = value.strip().removeprefix("/")
    if _VIEW_LOCATION.fullmatch(location):
        dashboard, view = location.split("/")
        return dashboard, view
    return None


def project_view(source: dict, path: str, relays: set[str]) -> dict | None:
    """Keep Lovelace cards, sections, and theme, replacing a known legacy controller."""
    original = next((view for view in source.get("views", []) if view.get("path") == path), None)
    if original is None:
        return None

    view = deepcopy(original)
    view.pop("visible", None)
    view.pop("subview", None)
    if view.get("type") == "sections":
        sections = view.setdefault("sections", [])
        if sections and sections[0].get("type") == "grid":
            cards = sections[0].setdefault("cards", [])
            _replace_source_controls(cards, relays)
        else:
            sections.insert(0, {"type": "grid", "cards": [deepcopy(CONTROL_CARD)]})
    elif view.get("type") == "panel" or view.get("panel"):
        # A Lovelace panel accepts one card, so keep its existing card in the same stack.
        original_cards = view.get("cards", [])
        view["cards"] = [
            {"type": "vertical-stack", "cards": [deepcopy(CONTROL_CARD), *original_cards]}
        ]
    else:
        view.setdefault("cards", []).insert(0, deepcopy(CONTROL_CARD))
    return view


def _replace_source_controls(cards: list[dict], relays: set[str]) -> None:
    """Replace the old header and two buttons only when both configured relays match."""
    if (
        len(cards) >= 2
        and len(relays) == 2
        and cards[0].get("type") == "markdown"
        and all(relay in cards[0].get("content", "") for relay in relays)
        and cards[1].get("type") == "grid"
    ):
        grid_cards = cards[1].get("cards", [])
        source_buttons = [
            index
            for index, card in enumerate(grid_cards)
            if card.get("type") == "button" and card.get("entity") in relays
        ]
        if {grid_cards[index]["entity"] for index in source_buttons} == relays:
            # The first native card owns source switching. Meter cards and every
            # later card still render their original data from this Home Assistant.
            cards[0] = deepcopy(CONTROL_CARD)
            for index in reversed(source_buttons):
                del grid_cards[index]
            if not grid_cards:
                del cards[1]
            return
    cards.insert(0, deepcopy(CONTROL_CARD))
