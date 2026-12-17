"""The spotlight tour of the Town Square, from the main window's side.

:class:`Touring` is the part of the main window that starts the tour: once on its
own, when a new profile's routine survey ends (finished or skipped), and whenever
Settings, Take the tour asks. It gathers the stops (each panel the layout places,
and the title bar's coin and buttons) and scrolls a panel into view for its stop.
Whether the tour has run is kept on this computer only.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from numbergoup.design import SPACE_L
from numbergoup.domain.settings import TOUR_SHOWN
from numbergoup.ui_qt.square.grid import SquareView
from numbergoup.ui_qt.tour.tour import SpotlightTour
from numbergoup.wording import tour as wording

if TYPE_CHECKING:
    from numbergoup.palette import Palette
    from numbergoup.service.book import Book
    from numbergoup.square.layout import Layout
    from numbergoup.ui_qt.main_window.pages import SquarePages
    from numbergoup.ui_qt.main_window.panels import SquarePanels
    from numbergoup.ui_qt.square.title_bar import TitleBar

T = TypeVar("T")

AGAIN = "Take the tour again any time from Settings."


class Touring:
    """The main window's spotlight tour (a mixin for it)."""

    title_bar: TitleBar | None
    panels: SquarePanels | None
    pages: SquarePages | None
    _tour: SpotlightTour | None = None

    if TYPE_CHECKING:  # what it uses from the rest of the window

        @property
        def book(self) -> Book:
            """The open profile's services (the window itself)."""
            raise NotImplementedError

        @property
        def colours(self) -> Palette:
            """The current palette (the window itself)."""
            raise NotImplementedError

        @property
        def layout_shown(self) -> Layout:
            """The Town Square's layout now (:mod:`~numbergoup.ui_qt.main_window.unlocking`)."""
            raise NotImplementedError

        def call(self, operation: Callable[..., T], *args: Any) -> T | None:
            """Run a data operation, reporting problems (the window itself)."""

        def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
            """Show ``message`` in the status line (the window itself)."""

        def close_page(self) -> None:
            """Go back to the panels (:mod:`~numbergoup.ui_qt.main_window.navigation`)."""

        def set_unlocked(self, on: bool) -> None:
            """Turn Unlock Mode on or off (:mod:`~numbergoup.ui_qt.main_window.unlocking`)."""

    @property
    def touring(self) -> bool:
        """Return whether the tour is on."""
        return self._tour is not None and isValid(self._tour) and self._tour.running

    def offer_tour(self) -> None:
        """Start the tour soon, if it hasn't run on this computer yet (a survey just ended)."""
        if self.book.setting(TOUR_SHOWN, False):
            return
        self.call(self.book.set_setting, TOUR_SHOWN, True)
        QTimer.singleShot(0, self.start_tour)  # once the panels are back in place

    def start_tour(self) -> None:
        """Show the Town Square's panels and tour them and the title bar."""
        if self.touring or not isinstance(self, QWidget):
            return
        self.close_page()
        self.set_unlocked(False)
        stops = self.tour_stops()
        if not stops:
            return
        self._tour = SpotlightTour(
            self, self.colours, stops, reveal=self._reveal, ended=self._tour_ended
        )
        self._tour.start()

    def tour_stops(self) -> list[tuple[wording.Stop, QWidget]]:
        """Return the tour's stops, each with the widget it lights."""
        bar = self.title_bar
        if bar is None or self.panels is None:
            return []
        parts: dict[str, QWidget] = {
            wording.COIN: bar.coin,
            wording.RECORDS: bar.records,
            wording.UNLOCK: bar.unlock,
            wording.SETTINGS: bar.settings,
            wording.MINI: bar.mini,
        }
        slots = self.panels.grid.slots
        for placement in self.layout_shown:
            slot = slots.get(placement.name)
            if slot is not None:
                parts.setdefault(placement.kind.key, slot)
        stops = wording.stops_for(parts)
        return [(stop, parts[stop.key]) for stop in stops if parts[stop.key].isVisible()]

    def _reveal(self, part: QWidget) -> None:
        """Scroll the Town Square to ``part``, if it's one of its panels."""
        view = self.pages.widget(0) if self.pages is not None else None
        if isinstance(view, SquareView) and view.grid.isAncestorOf(part):
            view.ensureWidgetVisible(part, 0, SPACE_L)

    def _tour_ended(self, seen: bool) -> None:
        self._tour = None
        self.say(("That's the Town Square. " if seen else "") + AGAIN)
