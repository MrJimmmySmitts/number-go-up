"""The Calendar panel (Qt): a month beside the picked day's agenda.

The month marks each day with your events (◆), the duties still due (○), the
tasks done (✓) and journal bullets (✎). One row tall or one column wide, the
panel shows only the agenda, and its arrows step a day at a time.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QBoxLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from numbergoup.domain.calendar import month_start, shift_month
from numbergoup.domain.text import short_date
from numbergoup.ui_qt.calendar.agenda import DayAgenda
from numbergoup.ui_qt.calendar.month import MonthGrid
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarHost


class CalendarPanel(QFrame):
    """The calendar: a month of marked days and what's on the one picked."""

    def __init__(self, host: CalendarHost, parent: QWidget | None = None) -> None:
        """Build the panel on today."""
        super().__init__(parent)
        self.host = host
        self.picked = host.book.today()
        self.compact = False
        self.setObjectName("card")
        box = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(6)
        heading = QLabel("Calendar")
        heading.setObjectName("heading")
        top.addWidget(heading)
        top.addStretch(1)
        self.back = self._button("‹", lambda: self.step(-1), "arrow")
        self.title = QLabel("")
        self.title.setObjectName("small")
        self.forward = self._button("›", lambda: self.step(1), "arrow")
        self.today_button = self._button("Today", self.go_today, "secondary")
        set_kind(self.today_button, size="small")
        for widget in (self.back, self.title, self.forward, self.today_button):
            top.addWidget(widget)
        box.addLayout(top)

        self._body = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._body.setSpacing(14)
        self.month = MonthGrid()
        self.month.picked.connect(self.pick)
        self.agenda = DayAgenda(host)
        self._body.addWidget(self.month, 3)
        self._body.addWidget(self.agenda, 2)
        box.addLayout(self._body, 1)
        self.refresh()

    @staticmethod
    def _button(text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show only the picked day's agenda when the panel is one row tall or one column wide."""
        self.compact = short or narrow
        self.month.setVisible(not self.compact)
        self.refresh()

    # ----- moving about -----

    def pick(self, day: date) -> None:
        """Show what's on ``day`` (turning the month to it if need be)."""
        self.picked = day
        self.refresh()

    def step(self, by: int) -> None:
        """Go ``by`` months on (a day at a time when compact)."""
        if self.compact:
            self.pick(self.picked + timedelta(days=by))
            return
        first = shift_month(month_start(self.picked), by)
        today = self.host.book.today()
        self.pick(today if month_start(today) == first else first)

    def go_today(self) -> None:
        """Show today."""
        self.pick(self.host.book.today())

    # ----- drawing -----

    def refresh(self) -> None:
        """Redraw the month and the picked day from the profile."""
        calendar = self.host.book.calendar
        today = self.host.book.today()
        if self.compact:
            self.title.setText(short_date(self.picked))
            self.agenda.show_day(calendar.on(self.picked))
            return
        first = month_start(self.picked)
        self.title.setText(f"{first:%B %Y}")
        days = calendar.month(first)
        self.month.show_month(days, first.month, today, self.picked)
        self.agenda.show_day(next(day for day in days if day.day == self.picked))
