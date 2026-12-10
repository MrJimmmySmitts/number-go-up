"""The full version on the phone: what's unlocked, and entering or removing a key.

:class:`Licensing` is the part of the companion the phone's tabs and its Full
version screen use. A key entered here syncs to the computer, and one entered
there arrives here, so a single key unlocks every linked device.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile

if TYPE_CHECKING:
    from sealbox.licence import Licence

    from numbergoup.licensing import Feature


class Licensing(OpenProfile):
    """The companion's licence actions (a part of it)."""

    def licence(self) -> Licence | None:
        """Return the open profile's licence, or ``None`` if there's no genuine key."""
        return self._with_book(lambda book: book.licence.current())

    def locked_features(self) -> frozenset[Feature]:
        """Return the features still locked on the open profile."""
        return self._with_book(lambda book: book.licence.locked())

    def enter_licence(self, text: str) -> Licence:
        """Check the key ``text`` and keep it (``UserError`` with a reason if it's refused)."""
        return self._change(lambda book: book.licence.enter(text))

    def remove_licence(self) -> None:
        """Forget the key (nothing made is deleted)."""
        self._change(lambda book: book.licence.remove())
