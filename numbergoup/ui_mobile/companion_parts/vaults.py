"""Magical Locks' Vaults of the Ancients on the phone, and the relics found in them.

:class:`Vaults` is the part of the companion the game screen keeps vaults through
(as :class:`~numbergoup.shelf.vaults.VaultAccess`). A vault in play stays on this
phone, so keeping one asks for no sync; a relic found is a change, and syncs like
everything else.
"""

from __future__ import annotations

from collections.abc import Collection

from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile


class Vaults(OpenProfile):
    """The companion's vaults in play and relics (a part of it)."""

    def form(self, mode: str) -> str | None:
        """Return the JSON of ``mode``'s vault in play on this phone (``None``: none)."""
        return self._with_book(lambda book: book.vaults.form(mode))

    def keep(self, mode: str, form: str) -> None:
        """Keep ``form`` as ``mode``'s vault in play, on this phone."""
        self._with_book(lambda book: book.vaults.keep(mode, form))

    def drop(self, mode: str) -> None:
        """Let ``mode``'s vault go (opened, or abandoned)."""
        self._with_book(lambda book: book.vaults.drop(mode))

    def relics(self) -> list[str]:
        """Return the relics found in every vault (from every device that's synced)."""
        return self._with_book(lambda book: book.vaults.relics())

    def note_relics(self, keys: Collection[str]) -> list[str]:
        """Note the relics in ``keys`` not noted before; return them."""
        return self._change(lambda book: book.vaults.note_relics(keys))
