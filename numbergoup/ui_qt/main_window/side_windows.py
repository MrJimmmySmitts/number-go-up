"""The windows the main window opens beside itself: Records, Mini view and "Link a phone".

:class:`SideWindows` is the part of the main window that opens and forgets them.
Each lives in a :class:`~numbergoup.ui_qt.main_window.window_slot.WindowSlot`
(the phones' window in :class:`~numbergoup.ui_qt.main_window.phones.Phones`).
Mini view takes the main window's place until it closes: it opens on the monitor the
main window was on, and the main window comes back on the monitor Mini view was on, as
it last was there (maximised, snapped to half the screen, or wherever it was left).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, cast

from PySide6.QtGui import QScreen
from PySide6.QtWidgets import QWidget

from numbergoup.domain.window_place import Place
from numbergoup.ui_qt.placement import place_of, screen_of, show_placed, target_screen

if TYPE_CHECKING:
    from numbergoup.service.book import Book
    from numbergoup.ui_qt.main_window.phones import Phones
    from numbergoup.ui_qt.main_window.window_slot import WindowSlot
    from numbergoup.ui_qt.windows.link_window import LinkWindow
    from numbergoup.ui_qt.windows.mini import MiniWindow
    from numbergoup.ui_qt.windows.records import RecordsWindow

T = TypeVar("T")

PLACE_SETTING = "window.place"
"""Where the full window sat when it last stepped aside or closed (this device only)."""


class SideWindows:
    """The main window's Records, Mini view and "Link a phone" windows (a mixin for it)."""

    phones: Phones
    _records: WindowSlot[RecordsWindow]
    _mini: WindowSlot[MiniWindow]

    if TYPE_CHECKING:  # what it uses from the rest of the window

        @property
        def book(self) -> Book:
            """The open profile's services (the window itself)."""
            raise NotImplementedError

        def call(self, operation: Callable[..., T], *args: Any) -> T | None:
            """Run a data operation, reporting problems (the window itself)."""

        def reload_editors(self) -> None:
            """Show the journal and note as saved (the window itself)."""

        def save_pending(self) -> None:
            """Save what's typed (:class:`~numbergoup.ui_qt.main_window.refreshing.Refreshing`)."""

        def set_unlocked(self, on: bool) -> None:
            """Turn Unlock Mode on or off (:mod:`numbergoup.ui_qt.main_window.unlocking`)."""

        def refresh(self, *, animate: bool = True) -> None:
            """Redraw what depends on tasks and XP (``Refreshing``)."""

        def hide(self) -> None:
            """Hide the window (Qt)."""

        def raise_(self) -> None:
            """Bring the window to the front (Qt)."""

        def close(self) -> bool:
            """Close the window (Qt)."""
            raise NotImplementedError

    # ----- Records -----

    @property
    def records(self) -> RecordsWindow | None:
        """Return the Records window, if it's open."""
        return self._records.window

    def open_records(self) -> None:
        """Show the Records window."""
        self._records.open()

    def close_records(self) -> None:
        """Forget the Records window once it has closed."""
        self._records.forget()

    # ----- Mini view -----

    @property
    def mini(self) -> MiniWindow | None:
        """Return the small always-on-top window, if it's showing."""
        return self._mini.window

    # ----- where the full window sits -----

    def show_placed(self, screen: QScreen | None = None) -> None:
        """Show the full window as it last was, on ``screen`` if given (else its own monitor).

        The first time, it opens maximised on the primary monitor.
        """
        place = Place.from_text(self.book.setting(PLACE_SETTING, ""))
        window = cast("QWidget", self)
        show_placed(window, place, target_screen(place, screen))

    def save_place(self) -> None:
        """Remember where the full window sits now (it's stepping aside or closing)."""
        window = cast("QWidget", self)
        if window.isVisible() and not window.isMinimized():
            self.call(self.book.set_setting, PLACE_SETTING, place_of(window).to_text())

    def open_mini(self) -> None:
        """Swap the full window for the small always-on-top one, on the same monitor."""
        self.save_pending()
        self.set_unlocked(False)
        self.save_place()
        mini = self._mini.get()
        # Asked for after the mini window is built, not before: a monitor held across
        # building it was found let go of by then (PySide's wrapper, after many windows).
        screen = screen_of(cast("QWidget", self))
        self.hide()
        mini.place_on(screen)
        mini.show()
        mini.raise_()

    def close_mini(self) -> None:
        """Close the small window and bring back the full one."""
        mini = self._mini.take()
        screen = None
        if mini is not None:
            mini.save_pending()
            mini.save_place()
            screen = screen_of(mini)
            mini.hide()
            mini.deleteLater()
            self.reload_editors()  # what the mini window wrote or saved
        self.show_placed(screen)
        self.raise_()
        self.refresh(animate=False)

    def quit_from_mini(self) -> None:
        """Quit from the mini window: keep its size, then close the full window too."""
        mini = self._mini.take()
        if mini is not None:
            mini.save_pending()
            mini.save_place()
            mini.deleteLater()
        self.close()

    # ----- "Link a phone" -----

    @property
    def link_window(self) -> LinkWindow | None:
        """Return the "Link a phone" window, if it's open (for tests and tools)."""
        return self.phones.window

    def open_link(self) -> None:
        """Show the "Link a phone" window."""
        self.phones.open_window()

    def close_link(self) -> None:
        """Forget the "Link a phone" window once it has closed."""
        self.phones.forget_window()
