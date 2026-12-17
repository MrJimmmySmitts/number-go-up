"""The Town Square's saved layouts, and Unlock Mode moving its panels.

There are two: the wide one (four columns), and a narrow window's (two columns, as
when the window is snapped to half the screen), each arranged and saved on its own.
Until the narrow one is first arranged, it's the wide one poured into two columns.
Which panels are folded is kept too, the same for both.
See :mod:`numbergoup.ui_qt.square`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QApplication

from numbergoup.service.book import Book
from numbergoup.square.arrange import reflow
from numbergoup.square.fold import FOLDED_SETTING, folded_of, to_stored
from numbergoup.square.layout import COLUMNS, NARROW_COLUMNS, Layout, PanelKind, Size
from numbergoup.square.stored import parse, to_text
from numbergoup.ui_qt.square.arranger import Arranger

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import Feedback
    from numbergoup.ui_qt.square.grid import SquareGrid

LAYOUT_SETTING = "tavern.layout"  # its name from when the home page was the Tavern
NARROW_SETTING = "tavern.layout.narrow"
"""The narrow window's layout (two columns); none until it's first arranged."""
UNLOCK_HINT = (
    "Unlock Mode: drag a panel to move it (onto another to swap them; anything in the way"
    " moves down); drag its corner or pick a size to resize it; ✕ Remove takes a panel"
    " away and Add panel puts it back. Lock the layout when done."
)


class SquareLayout:
    """Keeps the profile's layout and the :class:`Arranger` for the grid now showing."""

    def __init__(self, book: Book, feedback: Feedback) -> None:
        """Start from the layout ``book`` has saved."""
        self._book = book
        self._feedback = feedback
        self._layout: Layout = parse(book.setting(LAYOUT_SETTING, ""))
        self._wide = self._layout
        stored = book.setting(NARROW_SETTING, "")
        self._narrow: Layout | None = parse(stored, NARROW_COLUMNS) if stored else None
        self.arranger: Arranger | None = None
        """Moves the panels of the grid now showing (``None`` before one's built)."""

    def arrange(self, grid: SquareGrid) -> None:
        """Lay out a newly built ``grid`` (it holds every panel) as the layout was last shown."""
        self._layout = self.shown
        self.arranger = Arranger(grid, self._layout, save=self._save, refuse=self._refuse)
        grid.on_shape = self._reshape
        known = [kind.key for kind in PanelKind]
        grid.set_folded(folded_of(self._book.setting(FOLDED_SETTING, []), known))
        grid.on_fold = self._save_folds

    def for_columns(self, columns: int) -> Layout:
        """Return the layout for a grid ``columns`` wide: the wide one, or the narrow one."""
        if columns == COLUMNS:
            return self._wide
        return self._narrow or reflow(self._wide, columns)

    def _reshape(self, columns: int) -> None:
        """Show the layout for the grid's new shape (it was snapped, or let go)."""
        if self.arranger is not None:
            self.arranger.switch(self.for_columns(columns))
            self._layout = self.arranger.layout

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
        if layout.columns == COLUMNS:
            self._wide = layout
            self._feedback.call(self._book.set_setting, LAYOUT_SETTING, to_text(layout))
        else:
            self._narrow = layout
            self._feedback.call(self._book.set_setting, NARROW_SETTING, to_text(layout))

    def _save_folds(self, folded: frozenset[str]) -> None:
        self._feedback.call(self._book.set_setting, FOLDED_SETTING, to_stored(folded))

    def _refuse(self, reason: str) -> None:
        self._feedback.say(reason, error=True)
        QApplication.beep()
