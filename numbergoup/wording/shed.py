"""What the Garden Shed says about its pots."""

from __future__ import annotations

from numbergoup.games.shed.crops import Crop
from numbergoup.games.shed.pot import Pot
from numbergoup.games.shed.shed import Shed

NEEDS = {
    "water": "water",
    "nitrogen": "nitrogen (N feed)",
    "phosphorus": "phosphorus (P feed)",
    "potassium": "potassium (K feed)",
    "weeds": "weeding",
    "bugs": "bug spray",
}
HINT = "Pick something up from the Supplies bench, then click a pot to use it."
TAP_HINT = "Nothing in hand: tap a supply below to pick it up."
TAP_CONTROLS = (
    "Tap a supply below to pick it up; tap it again to put it down.",
    "With a supply in hand, tap pots to use it on them, one after another.",
    "With empty hands, tap a pot to look at it, or to harvest it once it's ripe.",
    "The shed grows in real time, even while you're away. Plants never die: neglected ones"
    " just stop growing.",
)
"""How to tend the shed on a touch screen, a line each (the help pop-up)."""


def stand_name(index: int) -> str:
    """Return a stand's name (counted from 1, left to right)."""
    return f"Stand {index + 1}"


def pot_title(pot: Pot) -> str:
    """Return what's in a pot, in a word or two."""
    if pot.crop is not None:
        return pot.crop.label
    return "Soil, nothing planted" if pot.soil else "Empty pot"


def pot_status(pot: Pot, *, touch: bool = False) -> str:
    """Return how a pot's plant is doing, in a line (said for a ``touch`` screen, or a mouse)."""
    if pot.crop is None:
        return "Plant some seeds here." if pot.soil else "Plant seeds: fresh soil comes with them."
    if pot.ripe:
        return f"Ripe! {'Tap' if touch else 'Click'} it with empty hands to harvest."
    state = "growing" if pot.speed() > 0 else "not growing"
    return f"{pot.growth:.0%} grown, {state}. Health {pot.health():.0%}."


def needs_text(pot: Pot) -> str:
    """Return what a pot needs, in a line ("" if nothing)."""
    if not pot.soil:
        return ""
    needs = [NEEDS[name] for name in pot.needs()]
    if pot.crop is None:
        needs = [need for need in needs if need == "weeding"]
    return f"Needs {', '.join(needs)}." if needs else "Needs nothing right now."


def harvested_text(shed: Shed) -> str:
    """Return what's been harvested so far."""
    total = shed.total_harvested
    if not total:
        return "Nothing harvested yet"
    parts = [f"{shed.harvested[crop]} {crop.label.lower()}" for crop in Crop]
    return f"{total} harvested ({', '.join(parts)})"


def shed_note(shed: Shed) -> str:
    """Return the shed in a few words, for its card in the Taproom."""
    if not shed.total_harvested and not shed.growing:
        return "Nothing planted yet"
    return f"{shed.total_harvested:,} harvested  ·  {shed.growing} growing"


def holding_text(label: str, *, touch: bool = False) -> str:
    """Return what's said about what's in hand (with a mouse, or on a ``touch`` screen)."""
    if touch:
        return f"Holding: {label}. Tap pots to use it; tap it again to put it down."
    return f"Holding: {label}. Click pots to use it; right-click to put it down."


def harvest_text(crop: Crop) -> str:
    """Return what's said on harvesting ``crop``."""
    return f"Harvested a {crop.label.lower()}, and two of its seeds."
