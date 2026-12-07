"""What the phone's Tavern tab shows, as plain data (no toolkit), read from a :class:`Book`.

The phone has the Taproom's coin and takings, and the games with their records
(those built for the phone so far can be played there). The upgrades are on
the computer.
"""

from __future__ import annotations

from dataclasses import dataclass

from greenhouse.greenhouse import Greenhouse

from numbergoup.games.arcade.scores import Scores
from numbergoup.service.book import Book
from numbergoup.service.taproom import TaproomState


@dataclass(frozen=True)
class Tavern:
    """The Tavern tab: the Taproom at one moment."""

    taproom: TaproomState
    scores: Scores  # the games' records
    shed: Greenhouse  # the Greenhouse as it is now


def tavern_of(book: Book) -> Tavern:
    """Read the Tavern tab from ``book`` (founding the Taproom on first look)."""
    return Tavern(book.taproom.state(), book.arcade.scores(), book.shed.state())
