"""What the prizes say, and the Prizes window's rows (shared by both UIs, no toolkit).

Boxes earned and opened, the odds, prices, and :func:`choices`: each cosmetic
with what its button does (wear it, take it off, or buy it with shards).
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.catalogue import ODDS, PRICES, SLOTS, Cosmetic, Slot, of
from numbergoup.games.prizes.collection import Collection
from numbergoup.service.prizes import Opened


def plural(count: int, word: str, many: str = "") -> str:
    """Return ``count`` and ``word``, or ``many`` (at first, ``word`` with an s) unless 1."""
    return f"{count:,} {word if count == 1 else many or word + 's'}"


def box_text(cabinet: Cabinet, waiting: int) -> str:
    """Return what's said when a box is earned (``waiting``: the boxes now to open)."""
    return f"A {cabinet.label} prize box! {plural(waiting, 'box', 'boxes')} to open in Prizes."


def button_text(collection: Collection, cabinet: Cabinet) -> str:
    """Return the Prizes button's words: how many boxes wait, if any."""
    waiting = collection.boxes_for(cabinet)
    return f"Prizes ({waiting:,})" if waiting else "Prizes"


def odds_text() -> str:
    """Return the odds of each rarity from a box, as they are."""
    return "Odds: " + " · ".join(f"{rarity.label} {chance}%" for rarity, chance in ODDS.items())


def cosmetic_text(cosmetic: Cosmetic) -> str:
    """Return a cosmetic's name, rarity and slot, such as ``Ocean (Rare body)``."""
    return f"{cosmetic.name} ({cosmetic.rarity.label} {cosmetic.slot.label.lower()})"


def opened_text(opened: Opened) -> str:
    """Return what's said when a box is opened."""
    if opened.new:
        return f"You got {cosmetic_text(opened.cosmetic)}!"
    return f"{opened.cosmetic.name} again: +{plural(opened.shards, 'shard')}."


def price_text(cosmetic: Cosmetic) -> str:
    """Return what a cosmetic costs in shards, for its Buy button."""
    return f"Buy · {plural(PRICES[cosmetic.rarity], 'shard')}"


WEAR = "wear"
TAKE_OFF = "take off"
BUY = "buy"


@dataclass(frozen=True)
class Choice:
    """One cosmetic in the Prizes window, and what its button does.

    ``action`` is :data:`WEAR`, :data:`TAKE_OFF` or :data:`BUY`; a Buy button is
    ``enabled`` only with the shards for it.
    """

    cosmetic: Cosmetic
    text: str
    action: str
    button: str
    enabled: bool = True


def summary_text(collection: Collection, cabinet: Cabinet) -> str:
    """Return the line at the top of the Prizes window: boxes to open, and the shards."""
    waiting = plural(collection.boxes_for(cabinet), "box", "boxes")
    return f"{waiting} to open  ·  {plural(collection.shards, 'shard')}"


def choices(collection: Collection, cabinet: Cabinet) -> list[tuple[Slot, list[Choice]]]:
    """Return ``cabinet``'s cosmetics by slot (in its slots' order), each with its button."""
    worn = collection.worn_in(cabinet)
    found: dict[Slot, list[Choice]] = {}
    for cosmetic in of(cabinet):
        text = cosmetic_text(cosmetic)
        if worn.get(cosmetic.slot) == cosmetic:
            choice = Choice(cosmetic, f"{text} · worn", TAKE_OFF, "Take off")
        elif collection.owns(cosmetic):
            choice = Choice(cosmetic, text, WEAR, "Wear")
        else:
            enabled = collection.can_buy(cosmetic)
            choice = Choice(cosmetic, text, BUY, price_text(cosmetic), enabled)
        found.setdefault(cosmetic.slot, []).append(choice)
    return [(slot, found[slot]) for slot in SLOTS.get(cabinet, ()) if slot in found]
