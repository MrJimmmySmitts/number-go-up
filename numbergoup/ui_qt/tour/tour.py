"""The spotlight tour: one stop after another, each lighting a part of the window.

:class:`SpotlightTour` is given the stops and the widget each lights. At each stop
it asks for the part to be brought into view (a panel below the fold is scrolled
to), lights what of it shows, and puts the card beside it. Next (→, Enter or Space)
and Back (← or Backspace) move along; Skip tour (Esc) or Done at the last stop ends
it. A part that's gone (the window rebuilt under it) ends the tour too.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from numbergoup.design import SPACE_L
from numbergoup.palette import Palette
from numbergoup.ui_qt.tour.card import TourCard
from numbergoup.ui_qt.tour.spotlight import Spotlight, card_place
from numbergoup.wording.tour import Stop

NEXT_KEYS = frozenset({Qt.Key.Key_Right, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space})
BACK_KEYS = frozenset({Qt.Key.Key_Left, Qt.Key.Key_Backspace})


class SpotlightTour(QObject):
    """A tour of ``window``: its stops, the spotlight over it, and the card."""

    def __init__(
        self,
        window: QWidget,
        palette: Palette,
        stops: Sequence[tuple[Stop, QWidget]],
        *,
        reveal: Callable[[QWidget], None],
        ended: Callable[[bool], None],
    ) -> None:
        """Get ready to tour ``window``'s ``stops``; :meth:`start` begins.

        ``reveal`` brings a stop's part into view; ``ended`` is told, once, whether the
        tour was seen to the end (``True``) or left early.
        """
        super().__init__(window)
        if not stops:
            raise ValueError("a tour needs a stop")
        self._window = window
        self._stops = tuple(stops)
        self._reveal = reveal
        self._ended = ended
        self.index = 0
        self.spotlight = Spotlight(window, palette)
        self.card = TourCard(palette, self.spotlight)
        self.card.next.clicked.connect(lambda _checked=False: self.next())
        self.card.back.clicked.connect(lambda _checked=False: self.back())
        self.card.skip.clicked.connect(lambda _checked=False: self.finish(seen=False))
        self.spotlight.installEventFilter(self)
        window.installEventFilter(self)
        self.running = False

    @property
    def stop(self) -> Stop:
        """Return the stop the tour is at."""
        return self._stops[self.index][0]

    @property
    def count(self) -> int:
        """Return how many stops the tour makes."""
        return len(self._stops)

    def start(self) -> None:
        """Cover the window and light the first stop."""
        self.running = True
        self.spotlight.setGeometry(self._window.rect())
        self.spotlight.show()
        self.spotlight.raise_()
        self.spotlight.setFocus(Qt.FocusReason.OtherFocusReason)
        self._show(glide=False)

    def next(self) -> None:
        """Go on to the next stop (or end the tour, from the last)."""
        if self.index == self.count - 1:
            self.finish(seen=True)
            return
        self.index += 1
        self._show(glide=True)

    def back(self) -> None:
        """Go back a stop (none before the first)."""
        if self.index:
            self.index -= 1
            self._show(glide=True)

    def finish(self, *, seen: bool) -> None:
        """End the tour (``seen`` to the end, or left early) and uncover the window."""
        if not self.running:
            return
        self.running = False
        self._window.removeEventFilter(self)
        self.spotlight.hide()
        self.spotlight.deleteLater()
        self._ended(seen)
        self.deleteLater()

    def _part(self) -> QRect | None:
        """Return the stop's part, as much of it as shows, in the window's coordinates."""
        target = self._stops[self.index][1]
        if not isValid(target) or not target.isVisible():
            return None
        shown = target.visibleRegion().boundingRect()
        if shown.isEmpty():
            shown = target.rect()
        return QRect(target.mapTo(self._window, shown.topLeft()), shown.size())

    def _show(self, *, glide: bool) -> None:
        """Bring the stop into view, light it, and show its card beside it."""
        if not self.running:
            return
        target = self._stops[self.index][1]
        if isValid(target):
            self._reveal(target)
        part = self._part()
        if part is None:
            self.finish(seen=False)
            return
        hole = self.spotlight.light(part, glide=glide)
        self.card.show_stop(self.stop, self.index, self.count)
        self.card.move(card_place(hole, self.card.size(), self.spotlight.rect(), SPACE_L))
        self.card.show()
        self.card.raise_()

    def _key(self, event: QKeyEvent) -> bool:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.finish(seen=False)
        elif key in NEXT_KEYS:
            self.next()
        elif key in BACK_KEYS:
            self.back()
        else:
            return False
        return True

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Take the tour's keys, and follow the window when it's resized."""
        if watched is self.spotlight and event.type() == QEvent.Type.KeyPress:
            return isinstance(event, QKeyEvent) and self._key(event)
        if watched is self._window and event.type() == QEvent.Type.Resize:
            self.spotlight.setGeometry(self._window.rect())
            QTimer.singleShot(0, self, lambda: self._show(glide=False))  # once panels settle
        return False
