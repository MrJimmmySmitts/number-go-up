"""How the Adventurers' board looks and reads: its icons and the words for trips."""

from __future__ import annotations

from numbergoup.games.adventurers import BOLD_TROPHIES, SURE_TROPHIES, Destination, Journey
from numbergoup.ui_qt.games.taproom.look import trophies_text

BOARD_ICON = "\N{WORLD MAP}"
CHRONICLE_ICON = "\N{OPEN BOOK}"
DESTINATION_ICONS = {
    Destination.MILL: "\N{HOUSE WITH GARDEN}",
    Destination.WOOD: "\N{DECIDUOUS TREE}",
    Destination.CRYPT: "\N{SKULL}",
    Destination.PEAK: "\N{SNOW CAPPED MOUNTAIN}",
}


def destination_text(destination: Destination) -> str:
    """Return what a trip to ``destination`` is like."""
    bonus = (
        f", plus {trophies_text(destination.bonus)} for getting there" if destination.bonus else ""
    )
    return f"{destination.label}: {destination.stops} stops{bonus}."


def sure_text(label: str) -> str:
    """Return the sure choice's button text, such as ``1  Take the worn path  (sure: 1)``."""
    return f"1  {label}  (sure: {SURE_TROPHIES})"


def bold_text(label: str) -> str:
    """Return the bold choice's button text, such as ``2  Pick the lock  (bold: 2 or none)``."""
    return f"2  {label}  (bold: {BOLD_TROPHIES} or none)"


def journey_text(journey: Journey) -> str:
    """Return a kept trip for the chronicle: where, what it found, and its story."""
    head = f"{DESTINATION_ICONS[journey.destination]} {journey.destination.label}"
    lines = "\n".join(journey.story)
    return f"{head}  ·  {trophies_text(journey.trophies)}\n{lines}"
