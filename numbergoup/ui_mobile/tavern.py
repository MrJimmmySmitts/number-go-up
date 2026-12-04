"""What the phone's Tavern tab shows, as plain data (no toolkit), read from a :class:`Book`.

The phone has the Taproom's coin and takings only. The games and upgrades are
on the computer.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.service.book import Book
from numbergoup.service.taproom import TaproomState


@dataclass(frozen=True)
class Tavern:
    """The Tavern tab: the Taproom at one moment."""

    taproom: TaproomState


def tavern_of(book: Book) -> Tavern:
    """Read the Tavern tab from ``book`` (founding the Taproom on first look)."""
    return Tavern(book.taproom.state())
