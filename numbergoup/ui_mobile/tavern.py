"""What the phone's Tavern tab shows, as plain data (no toolkit), read from a :class:`Book`.

The phone has the Tavern's idle parts only: the Taproom's coin and takings, the
Garden and the hearth fire. The active games and upgrades stay on the computer.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.service.book import Book
from numbergoup.service.garden import GardenState
from numbergoup.service.hearth import HearthState
from numbergoup.service.taproom import TaproomState


@dataclass(frozen=True)
class Tavern:
    """The Tavern tab: the Taproom, the Garden and the hearth fire at one moment."""

    taproom: TaproomState
    garden: GardenState
    hearth: HearthState


def tavern_of(book: Book) -> Tavern:
    """Read the Tavern tab from ``book`` (founding the Taproom on first look)."""
    taproom = book.taproom.state()  # first: it founds the Taproom
    return Tavern(taproom, book.garden.state(), book.hearth.state())
