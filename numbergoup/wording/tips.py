"""Tooltips' level and their flavour: shared words, no toolkit.

Every element has a tooltip: what it does or shows where there's something
useful to say, and otherwise a line of flavour, as an RPG item has. The Tooltips
setting picks how many show: **Full** (all, with flavour), **Useful only** (no
flavour, and nothing where flavour was all there was) or **Off**.
"""

from __future__ import annotations

import hashlib
from enum import Enum


class TipLevel(str, Enum):
    """How many tooltips show (the Tooltips setting)."""

    FULL = "full"
    USEFUL = "useful"
    OFF = "off"

    @property
    def label(self) -> str:
        """Return the level's name as people see it."""
        return {"full": "Full", "useful": "Useful only", "off": "Off"}[self.value]


TIPS_SETTING = "tips"
"""The stored Tooltips setting: a :class:`TipLevel` value (stays on the device)."""

TIP_HINTS = {
    TipLevel.FULL: "Every tooltip, with a line of flavour",
    TipLevel.USEFUL: "Only tooltips that say something useful",
    TipLevel.OFF: "No tooltips",
}

FLAVOUR = (
    "The quill is mightier than the sword, and lighter to carry.",
    "Adventurers who read the small print live longer.",
    "A tavern rumour says this does something. The rumour is right.",
    "Polished by a thousand careful clicks.",
    "The guild's scribes approve.",
    "Forged in the fires of good intentions.",
    "It hums faintly when nobody is looking.",
    "Every hero has to start somewhere. Here is as good as anywhere.",
    "Do not feed after midnight.",
    "The bard has written a song about this. It is not very good.",
    "Smells faintly of parchment and ambition.",
    "Handle with care: contains progress.",
    "The dungeon master nods approvingly.",
    "Rumoured to be enchanted. Possibly just well made.",
    "A wizard did it.",
    "Fits neatly in a satchel.",
    "Small steps, long roads.",
    "No dragons were harmed in the making of this.",
    "The innkeeper keeps a spare behind the bar.",
    "It glows a little brighter for every task done.",
    "Approved for use by heroes, apprentices and the merely curious.",
    "One click closer to legend.",
    "The map is not the territory, but it helps.",
    "Even the bravest knight checks their list twice.",
    "Wear it with pride. Or click it. Clicking also works.",
    "Lamplight and ledger: the hero's quiet hour.",
    "This one rolled a natural twenty on usefulness.",
    "Older than it looks, younger than the tavern.",
    "A trusty companion on any quest.",
    "Its maker signed it in very small runes.",
    "Gold is nice. Finished things are nicer.",
    "The town crier would shout about this, if asked nicely.",
    "Sturdy, reliable, and mostly free of goblins.",
    "Keep your friends close and your to-do list closer.",
    "Somewhere a scribe is very proud of this.",
    "It does exactly what it says. Rare, in these lands.",
    "Bards will sing of the day you clicked this.",
    "Built to last a hundred campaigns.",
    "Tested on volunteers from the Adventurers' Guild.",
    "Mind the edges: they are sharp with purpose.",
)
"""The lines of flavour an element with nothing more useful to say shows."""


def flavour(key: str) -> str:
    """Return a line of flavour for ``key``: the same line for the same key, every time."""
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return FLAVOUR[int.from_bytes(digest[:4], "big") % len(FLAVOUR)]


def tip_level_named(value: object, default: TipLevel = TipLevel.FULL) -> TipLevel:
    """Return the level a stored setting names, or ``default`` for anything else."""
    try:
        return TipLevel(value)
    except ValueError:
        return default
