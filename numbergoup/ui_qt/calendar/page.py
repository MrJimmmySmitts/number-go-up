"""The full calendar's page (Qt): a month of days beside the picked day, in the panels' place.

The Calendar panel opens it (on today, or on a day it lists). The month shows
each day's events and notes; clicking a day picks it, and the side shows it
whole, to add, change and delete its events and notes. Clicking an event, in
the month or on the side, opens it to change its title, day and time or delete
it. Arrows turn the months; the way back (or Esc) returns to the Town Square.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_M, SPACE_XL
from numbergoup.domain.calendar import month_start, shift_month
from numbergoup.domain.events import Event
from numbergoup.ui_qt.calendar.agenda import DayAgenda
from numbergoup.ui_qt.calendar.board import MonthBoard
from numbergoup.ui_qt.calendar.event_edit import show_menu
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarPageHost

SIDE_WIDTH = 340
"""How wide the picked day's side is, in pixels."""


class CalendarPage(QWidget):
    """The calendar, full size: the month, and the day picked in it."""

    def __init__(self, host: CalendarPageHost, parent: QWidget | None = None) -> None:
        """Build the page on today."""
        super().__init__(parent)
        self.host = host
        self.picked = host.book.today()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.back = self._button("‹ The Town Square", host.close_calendar, "secondary")
        self.back.setToolTip("Back to the Town Square (Esc)")
        top.addWidget(self.back)
        title = QLabel("Calendar")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        self.earlier = self._button("‹", lambda: self.step(-1), "arrow")
        self.earlier.setToolTip("The month before")
        self.title = QLabel("")
        self.title.setObjectName("heading")
        self.title.setMinimumWidth(150)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.later = self._button("›", lambda: self.step(1), "arrow")
        self.later.setToolTip("The month after")
        self.today_button = self._button("Today", self.go_today, "secondary")
        self.today_button.setToolTip("Back to today")
        for widget in (self.earlier, self.title, self.later, self.today_button):
            top.addWidget(widget)
        outer.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(12)
        month_card, month_box = self._card()
        self.board = MonthBoard(host.colours)
        self.board.picked.connect(self.pick)
        self.board.event_opened.connect(self.open_event)
        self.board.event_menu.connect(self.event_menu)
        month_box.addWidget(self.board)
        day_card, day_box = self._card()
        day_card.setFixedWidth(SIDE_WIDTH)
        self.agenda = DayAgenda(host)
        day_box.addWidget(self.agenda)
        body.addWidget(month_card, 1)
        body.addWidget(day_card)
        outer.addLayout(body, 1)

    @staticmethod
    def _button(text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    @staticmethod
    def _card() -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
        return card, box

    def opened(self) -> None:
        """Take the keyboard, so Esc goes back."""
        self.setFocus()

    # ----- moving about -----

    def pick(self, day: date) -> None:
        """Show ``day`` beside its month."""
        self.picked = day
        self.refresh()

    def open_event(self, event: Event) -> None:
        """Open ``event`` in its window, to change or delete it."""
        self.agenda.open_event(event)

    def event_menu(self, point: QPoint, event: Event) -> None:
        """Offer what the picked day's menu offers for ``event``, at ``point`` on the screen."""
        show_menu(self, point, self.agenda.event_actions(event))

    def step(self, by: int) -> None:
        """Go ``by`` months on, picking today in this month and the first day in others."""
        first = shift_month(month_start(self.picked), by)
        today = self.host.book.today()
        self.pick(today if month_start(today) == first else first)

    def pick_or_today(self, day: date | None) -> None:
        """Show ``day``, or today if it's ``None``."""
        self.pick(day or self.host.book.today())

    def go_today(self) -> None:
        """Show today."""
        self.pick(self.host.book.today())

    # ----- drawing -----

    def refresh(self) -> None:
        """Redraw the month and the picked day from the profile."""
        first = month_start(self.picked)
        self.title.setText(f"{first:%B %Y}")
        days = self.host.book.calendar.month(first)
        self.board.show_month(days, first.month, self.host.book.today(), self.picked)
        self.agenda.show_day(next(day for day in days if day.day == self.picked))

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the Town Square on Esc."""
        if event.key() == Qt.Key.Key_Escape:
            self.host.close_calendar()
            event.accept()
        else:
            super().keyPressEvent(event)
