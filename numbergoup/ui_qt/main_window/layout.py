"""The Town Square's saved layout, and Unlock Mode moving its panels.

See :mod:`numbergoup.ui_qt.square`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QApplication

from numbergoup.service.book import Book
from numbergoup.square.layout import Layout, PanelKind, Size
from numbergoup.square.stored import parse, to_text
from numbergoup.ui_qt.square.arranger import Arranger, MakeSlot

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import Feedback
    from numbergoup.ui_qt.square.grid import SquareGrid

LAYOUT_SETTING = "tavern.layout"  # its name from when the home page was the Tavern
UNLOCK_HINT = (
    "Unlock Mode: drag a panel to move it (onto another to swap them; anything in the way"
    " moves down); drag its corner or pick a size to resize it; Add panel places another"
    " board or Side Quests. Lock the layout when done."
)


class SquareLayout:
    """Keeps the profile's layout and the :class:`Arranger` for the grid now showing."""

    def __init__(self, book: Book, feedback: Feedback) -> None:
        """Start from the layout ``book`` has saved."""
        self._book = book
        self._feedback = feedback
        self._layout: Layout = parse(book.setting(LAYOUT_SETTING, ""))
        self.arranger: Arranger | None = None
        """Moves the panels of the grid now showing (``None`` before one's built)."""

    def arrange(self, grid: SquareGrid, make_slot: MakeSlot) -> None:
        """Lay out a newly built ``grid`` as the layout was last shown.

        ``make_slot`` makes the panel for a copy placed while it's showing.
        """
        self._layout = self.shown
        self.arranger = Arranger(
            grid, self._layout, save=self._save, refuse=self._refuse, make_slot=make_slot
        )

    def forget(self) -> None:
        """Let go of the grid (the window is closing)."""
        self.arranger = None

    @property
    def shown(self) -> Layout:
        """Return the layout showing now."""
        return self.arranger.layout if self.arranger is not None else self._layout

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self.arranger is not None and self.arranger.unlocked

    def would_change(self, on: bool) -> bool:
        """Return whether turning Unlock Mode ``on`` (or off) would change anything."""
        return self.arranger is not None and on != self.unlocked

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on or off (off saves the layout)."""
        if self.arranger is not None:
            self.arranger.set_unlocked(on)

    def reset(self) -> None:
        """Put the panels back where a new profile has them."""
        if self.arranger is not None:
            self.arranger.reset()

    def size_choices(self, name: str) -> list[tuple[Size, bool]]:
        """Return the sizes the panel placed as ``name`` could take, and whether each fits."""
        return self.arranger.size_choices(name) if self.arranger is not None else []

    def add(self, kind: PanelKind) -> None:
        """Place another panel of ``kind`` (in Unlock Mode)."""
        if self.arranger is not None:
            self.arranger.add(kind)

    def _save(self, layout: Layout) -> None:
        self._layout = layout
        self._feedback.call(self._book.set_setting, LAYOUT_SETTING, to_text(layout))

    def _refuse(self, reason: str) -> None:
        self._feedback.say(reason, error=True)
        QApplication.beep()
