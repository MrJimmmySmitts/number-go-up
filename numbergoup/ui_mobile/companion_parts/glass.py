"""The Hourglass's shards and crystals on the phone: a change each, so they sync."""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile

if TYPE_CHECKING:
    from magicallocks.embed import Glass


class Shards(OpenProfile):
    """The companion's shards and crystals (a part of it)."""

    def glass(self) -> Glass:
        """Return the shards and crystals (from every device that's synced)."""
        return self._with_book(lambda book: book.glass.glass())

    def earn_shards(self, shards: int) -> None:
        """Note ``shards`` earned in a run."""
        self._change(lambda book: book.glass.earn(shards))

    def fill_crystal(self, key: str, shards: int) -> bool:
        """Pour ``shards`` into the unlock ``key``'s crystals; return whether any went in."""
        return self._change(lambda book: book.glass.fill(key, shards))
