"""The blade on the anvil: its quality, its grade, and the ball's heat (no toolkit).

A blade starts at :data:`START` quality, from 0 to 100. Each block broken moves
it by the block's quality times the heat's factor, so a hot ball makes good
blocks better and bad ones worse. Clearing the wall finishes the blade with a
:class:`Grade`, shown in the rarity colours, and a bonus to the score.
"""

from __future__ import annotations

from enum import Enum

from numbergoup.domain.rarity import Rarity

START = 50.0
BEST = 100.0
HEAT_FACTORS = (1.0, 1.5, 2.0, 3.0)
"""What each heat level (cold, warm, hot, white) multiplies a block's quality by."""
HOTTEST = len(HEAT_FACTORS) - 1


class Grade(Enum):
    """A finished blade's grade: (name, least quality, rarity colour, bonus points)."""

    SCRAP = ("Scrap", 0, Rarity.COMMON, 0)
    PLAIN = ("Plain", 20, Rarity.UNCOMMON, 10)
    FINE = ("Fine", 40, Rarity.RARE, 25)
    SUPERIOR = ("Superior", 60, Rarity.EPIC, 50)
    MASTERWORK = ("Masterwork", 80, Rarity.LEGENDARY, 100)

    def __init__(self, label: str, least: int, rarity: Rarity, bonus: int) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.least = least
        self.rarity = rarity
        self.bonus = bonus


def grade_of(quality: float) -> Grade:
    """Return the grade a blade of ``quality`` gets."""
    return [grade for grade in Grade if quality >= grade.least][-1]


def tempered(quality: float, change: int, heat: int) -> float:
    """Return ``quality`` after a block's ``change`` at ``heat``, kept from 0 to 100."""
    return min(max(quality + change * HEAT_FACTORS[heat], 0.0), BEST)
