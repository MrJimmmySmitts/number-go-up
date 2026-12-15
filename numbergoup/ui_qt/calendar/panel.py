"""The Calendar panel (Qt): what's coming up, a quick way to add an event, and the full calendar.

The panel lists the next two weeks' events and day notes, day by day. **+ Event**
opens a small window to add one, and clicking an event opens the same window to
change or delete it (right-click for a quick delete). **Full calendar** (or
clicking a note) opens the calendar's page in the panels' place, a month of
days to plan in. The list scrolls; one cell small, the panel shows only the
first few lines.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XL
from numbergoup.domain.events import Event
from numbergoup.ui_qt.calendar.event_dialog import EventDialog
from numbergoup.ui_qt.calendar.event_edit import event_actions, open_event, show_menu
from numbergoup.ui_qt.calendar.upcoming import UpcomingList
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.banner import with_banner

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarHost

SMALL_LINES = 4
"""How many lines a small panel shows."""


class CalendarPanel(QFrame):
    """The calendar in the Town Square: what's coming up, with buttons to add and to see more."""

    def __init__(self, host: CalendarHost, parent: QWidget | None = None) -> None:
        """Build the panel."""
        super().__init__(parent)
        self.host = host
        self.compact = False
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
        box.setSpacing(8)

        top = with_banner(self, box)
        top.setSpacing(SPACE_S)
        self.heading = QLabel("Calendar")
        self.heading.setObjectName("heading")
        top.addWidget(self.heading)
        self.subtitle = QLabel("Coming up")
        self.subtitle.setObjectName("small")
        top.addWidget(self.subtitle)
        top.addStretch(1)
        self.add_button = self._button("+ Event", self.add_event, "primary")
        self.add_button.setToolTip("Add an event: a time, a day, what it is")
        self.full_button = self._button("Full calendar", self.open_full, "secondary")
        self.full_button.setToolTip("Open the month, with each day's events, notes and duties")
        top.addWidget(self.add_button)
        top.addWidget(self.full_button)

        self.upcoming = UpcomingList(host.colours)
        self.upcoming.opened.connect(self.open_day)
        self.upcoming.event_opened.connect(self.open_event)
        self.upcoming.event_menu.connect(self.event_menu)
        box.addWidget(self.upcoming, 1)
        self.refresh()

    @staticmethod
    def _button(text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind, size="small")
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show only the first lines when the panel is small, and shorter words when narrow."""
        self.compact = short and narrow
        self.heading.setVisible(not narrow)
        self.subtitle.setVisible(not (short or narrow))
        self.full_button.setText("Month" if narrow else "Full calendar")
        self.refresh()

    # ----- going places -----

    def add_event(self) -> None:
        """Open the small window for adding an event, on today."""
        EventDialog(self.host, self.host.book.today()).exec()

    def open_event(self, event: Event) -> None:
        """Open ``event`` in its window, to change or delete it."""
        open_event(self.host, event)

    def event_menu(self, point: QPoint, event: Event) -> None:
        """Offer opening or deleting ``event``, at ``point`` on the screen."""
        show_menu(self, point, event_actions(self.host, event))

    def open_full(self) -> None:
        """Open the full calendar on today."""
        self.host.open_calendar()

    def open_day(self, day: date) -> None:
        """Open the full calendar on ``day``."""
        self.host.open_calendar(day)

    # ----- drawing -----

    def refresh(self) -> None:
        """Redraw what's coming up from the profile."""
        calendar = self.host.book.calendar
        self.upcoming.show_days(
            calendar.upcoming(), self.host.book.today(), most=SMALL_LINES if self.compact else 0
        )
