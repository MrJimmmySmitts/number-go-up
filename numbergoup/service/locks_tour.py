"""When Magical Locks' tour of its modes is taken: before the first game of it, or asked for.

The tour is the game's own (:func:`magicallocks.modestour.modes_tour`); this says when it's
due in the open profile, for the desktop's page and the phone's screen alike. Whether it's
been shown stays on the device, as the Town Square's tour does, but a profile that has
played the game anywhere isn't shown it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from magicallocks.embed import modes_tour

from numbergoup.domain.settings import LOCKS_TOUR_SHOWN
from numbergoup.games.cabinets import Cabinet
from numbergoup.service.arcade import variant_setting

if TYPE_CHECKING:
    from arcadeshell.tour import GameTour

    from numbergoup.service.book import Book


def locks_tour(book: Book, *, asked: bool = False) -> GameTour | None:
    """Return the tour if it's to be taken now, and note that it's shown (``None``: it isn't).

    ``asked``: whatever's been shown or played before.
    """
    picked = book.setting(variant_setting(Cabinet.MINES), "")
    if not asked:
        played = picked or book.arcade.scores().plays(Cabinet.MINES)
        if played or book.setting(LOCKS_TOUR_SHOWN, False):
            return None
    book.set_setting(LOCKS_TOUR_SHOWN, True)
    return modes_tour(lesson_next=not picked)
