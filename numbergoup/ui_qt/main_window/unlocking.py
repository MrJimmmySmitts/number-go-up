"""Unlock Mode from the main window: turning it on and off, and resetting the layout.

:class:`Unlocking` is the part of the main window the title bar uses for Unlock
Mode; :class:`~numbergoup.ui_qt.main_window.layout.SquareLayout` does the work.
Unlocking saves what's typed and shows the panels (it arranges them); locking
saves the layout.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.ui_qt.main_window.layout import UNLOCK_HINT

if TYPE_CHECKING:
    from numbergoup.square.layout import Layout, PanelKind
    from numbergoup.ui_qt.main_window.layout import SquareLayout
    from numbergoup.ui_qt.square.title_bar import TitleBar


class Unlocking:
    """The main window's Unlock Mode (a mixin for it)."""

    square_layout: SquareLayout
    title_bar: TitleBar | None

    if TYPE_CHECKING:  # what it uses from the rest of the window

        def save_pending(self) -> None:
            """Save what's typed (:class:`~numbergoup.ui_qt.main_window.refreshing.Refreshing`)."""

        def close_page(self) -> None:
            """Show the panels (:mod:`numbergoup.ui_qt.main_window.navigation`)."""

        def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
            """Show ``message`` in the status line (the window itself)."""

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self.square_layout.unlocked

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on (panels can be moved and resized) or off (saving the layout)."""
        if not self.square_layout.would_change(on):
            return
        if on:
            self.save_pending()
            self.close_page()  # Unlock Mode arranges the panels, so show them
        self.square_layout.set_unlocked(on)
        if self.title_bar is not None:
            self.title_bar.show_unlocked(on)
        self.say(UNLOCK_HINT if on else "Layout saved.", seconds=30 if on else 4)

    def reset_layout(self) -> None:
        """Put the panels back where a new profile has them."""
        self.square_layout.reset()

    def add_panel(self, kind: PanelKind) -> None:
        """Place another panel of ``kind`` in the first free space (in Unlock Mode)."""
        self.square_layout.add(kind)

    @property
    def layout_shown(self) -> Layout:
        """Return the Town Square's current layout."""
        return self.square_layout.shown
