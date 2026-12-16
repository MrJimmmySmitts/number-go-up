"""Which quest a step's XP belongs to, so the same quest can't pay twice.

A step is named by its quest's title, its milestone and its own title (case and
spaces aside). The first quest to tick a step of that name off *claims* it, and
keeps the claim: another quest with the same step (the quest imported or added from
the Quest Tome again, a copy of it) can tick it off, but it pays nothing for it, and
nothing is said. A milestone pays its bonus, and the whole quest its bonus and prize
box, only if a step in it paid.

Claims are kept in the ledger (:data:`GAME`), so they sync like a game's entries;
two devices that claim the same step before syncing agree on the first, by the
ledger's order. A step ticked before claims were kept has none: it pays as it did,
and is claimed for the quest that ticked it first when another copy is ticked.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

GAME = "quest claims"
"""The ledger's name for the claims' entries."""
CLAIM = "claim"
"""Their action."""

MAX_KEY = 600
"""The longest key a claim may have (a quest title, a milestone and a step title, joined)."""
MAX_UID = 100
"""The longest quest uid a claim may name."""


def step_key(quest_title: str, stage: str, step_title: str) -> str:
    """Return the name a step is claimed by: its quest's title, its milestone and its title."""
    return "|".join(" ".join(part.split()).casefold() for part in (quest_title, stage, step_title))


@dataclass(frozen=True)
class Claim:
    """A step's name, and the quest (by uid) its XP belongs to."""

    key: str
    quest: str

    def data(self) -> dict[str, object]:
        """Return the claim as its ledger entry's data."""
        return {"key": self.key, "quest": self.quest}

    @classmethod
    def from_data(cls, data: Mapping[str, object]) -> Claim | None:
        """Return the claim in a ledger entry's ``data``, or ``None`` if it isn't one."""
        key, quest = data.get("key"), data.get("quest")
        if not isinstance(key, str) or not key or len(key) > MAX_KEY:
            return None
        if not isinstance(quest, str) or not quest or len(quest) > MAX_UID:
            return None
        return cls(key, quest)


def owners(claims: Iterable[Claim]) -> dict[str, str]:
    """Return each claimed step's quest uid, by key: the first claim (in ledger order) wins."""
    found: dict[str, str] = {}
    for claim in claims:
        found.setdefault(claim.key, claim.quest)
    return found
