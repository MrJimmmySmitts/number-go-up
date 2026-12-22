"""Magical Locks' tour of its modes, on the game's page (Qt).

It's arcadeshell's (:func:`~arcadeshell.qt.tour.game.tour_page`), with the app's style and
Animations level; :func:`~numbergoup.service.locks_tour.locks_tour` says when it's due.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from arcadeshell.qt.tour.game import tour_page
from PySide6.QtCore import QTimer

from numbergoup.games.cabinets import Cabinet
from numbergoup.service.locks_tour import locks_tour
from numbergoup.shelf import cabinet_of
from numbergoup.ui_qt.motion import glide_ms
from numbergoup.ui_qt.style import stylesheet

if TYPE_CHECKING:
    from arcadeshell.qt.page import GamePage
    from arcadeshell.qt.tour.tour import SpotlightTour

    from numbergoup.ui_qt.host import ArcadeHost


class LocksTour:
    """The tour of the modes on ``page``, when Magical Locks is played there."""

    def __init__(self, page: GamePage, host: ArcadeHost) -> None:
        """Get ready; :meth:`offer` is told of each game put on the page."""
        self.page = page
        self.host = host
        self.asked = False  # take it with the next game, seen before or not
        self.tour: SpotlightTour | None = None  # the last one taken

    def offer(self) -> None:
        """Take the tour soon, if the game just put on the page is Magical Locks and it's due."""
        spec = self.page.view.spec
        if spec is not None and cabinet_of(spec) is Cabinet.MINES:
            QTimer.singleShot(0, self.page, self._take)  # (once the page is laid out)

    def _take(self) -> None:
        spec = self.page.view.spec
        if not self.page.isVisible() or spec is None or cabinet_of(spec) is not Cabinet.MINES:
            return  # (left already)
        asked, self.asked = self.asked, False
        due = self.host.call(lambda: (locks_tour(self.host.book, asked=asked),))
        if due is not None and due[0] is not None:  # (a call giving None gives True)
            self.tour = tour_page(
                self.page, due[0], style=stylesheet(self.host.colours), glide_ms=glide_ms
            )
