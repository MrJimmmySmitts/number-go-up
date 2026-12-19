"""The journal as a task: tiers by bullet count, its state, and bullets."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import with_bonus

JOURNAL_SKILLS = (Skill.WISDOM,)


_JOURNAL_TIERS = (
    (12, Rarity.LEGENDARY),
    (8, Rarity.EPIC),
    (5, Rarity.RARE),
    (3, Rarity.UNCOMMON),
    (1, Rarity.COMMON),
)


def journal_tier(bullets: int) -> Rarity | None:
    """Return the rarity a day's journal earns for ``bullets`` bullets."""
    return next((rarity for minimum, rarity in _JOURNAL_TIERS if bullets >= minimum), None)


def next_journal_tier(bullets: int) -> tuple[int, Rarity] | None:
    """Return how many bullets reach the next tier, and that tier."""
    for minimum, rarity in reversed(_JOURNAL_TIERS):
        if bullets < minimum:
            return minimum, rarity
    return None


@dataclass(frozen=True)
class JournalState:
    """How a day's journal is doing as an automatic task."""

    day: date
    bullets: int
    tier: Rarity | None
    next_tier: tuple[int, Rarity] | None
    streak: int
    bonus_percent: int

    @property
    def reward(self) -> int:
        """Return the XP the day's journal is worth."""
        return 0 if self.tier is None else with_bonus(self.tier.xp, self.bonus_percent)


@dataclass(frozen=True)
class JournalEntry:
    """One bullet in the journal, filed under the date it was written for.

    ``level`` is how far it sits under the bullets above it
    (:mod:`~numbergoup.domain.outline`); only the top bullets count towards the tier.
    """

    id: int
    day: date
    text: str
    position: float
    updated: datetime
    level: int = 0
