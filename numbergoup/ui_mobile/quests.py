"""What the phone's Side Quests tab shows, as plain data (no toolkit), read from a :class:`Book`.

The games with their records (each built for the phone can be played there),
as the desktop's Side Quests panel has them.
"""

from __future__ import annotations

from dataclasses import dataclass

from greenhouse.greenhouse import Greenhouse

from numbergoup.games.arcade.scores import Scores
from numbergoup.service.book import Book


@dataclass(frozen=True)
class SideQuests:
    """The Side Quests tab at one moment."""

    scores: Scores  # the games' records
    shed: Greenhouse  # the Greenhouse as it is now


def quests_of(book: Book) -> SideQuests:
    """Read the Side Quests tab from ``book``."""
    return SideQuests(book.arcade.scores(), book.shed.state())
