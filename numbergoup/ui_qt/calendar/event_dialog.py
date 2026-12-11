"""A small window for adding an event quickly (Qt): what, which day, and a time if any.

The Calendar panel's **+ Event** opens it on today; the day button opens a
calendar to pick another. The service checks what's typed: a refusal is said,
and the window stays open with what was typed.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.domain.text import long_date
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarHost


class EventDialog(QDialog):
    """Add an event: a title, a day (today unless picked) and a time (empty for all day)."""

    def __init__(self, host: CalendarHost, day: date) -> None:
        """Build the window, on ``day``."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.day = day
        palette = host.colours
        self.setWindowTitle("New event")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        label = QLabel("NEW EVENT")
        label.setObjectName("tiny")
        box.addWidget(label)
        self.title_field = QLineEdit()
        self.title_field.setToolTip("What's on")
        self.title_field.setPlaceholderText("What's on?")
        self.title_field.setMaxLength(MAX_TITLE_LENGTH)
        self.title_field.setMinimumWidth(340)
        box.addWidget(self.title_field)

        when = QHBoxLayout()
        when.setSpacing(SPACE_S)
        self.day_button = QPushButton("")
        self.day_button.setToolTip("Pick the day it's on")
        set_kind(self.day_button, kind="picker")
        self.day_button.clicked.connect(lambda _checked=False: self.pick_day())
        when.addWidget(self.day_button, 1)
        self.time_field = QLineEdit()
        self.time_field.setToolTip("When, such as 9am or 14:30 (optional)")
        self.time_field.setPlaceholderText("Time")
        self.time_field.setToolTip(
            card(
                host.colours,
                "Time",
                details=("Such as 9:30 or 7pm",),
                hint="Leave it empty for all day.",
            )
        )
        self.time_field.setMaxLength(8)
        self.time_field.setFixedWidth(90)
        when.addWidget(self.time_field)
        box.addLayout(when)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setToolTip("Close without adding it")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.add_button = QPushButton("Add event")
        self.add_button.setToolTip("Add it to the calendar")
        set_kind(self.add_button, kind="primary")
        self.add_button.setDefault(True)
        self.add_button.clicked.connect(lambda _checked=False: self.add())
        buttons.addWidget(cancel)
        buttons.addWidget(self.add_button)
        box.addLayout(buttons)
        for field in (self.title_field, self.time_field):
            field.returnPressed.connect(self.add)
        self._show_day()

    def _show_day(self) -> None:
        self.day_button.setText(f"On {long_date(self.day)}  ▾")

    def pick_day(self) -> None:
        """Ask for another day on a calendar."""
        picker = DatePicker(
            self, self.host.colours, selected=self.day, today=self.host.book.today(), title="ON"
        )
        picked = picker.ask(self.day_button.mapToGlobal(self.day_button.rect().bottomLeft()))
        if picked is not None:
            self.day = picked
            self._show_day()

    def add(self) -> None:
        """Add the event and close; keep the window open if it can't be added."""
        if not self.title_field.text().strip():
            self.title_field.setFocus()
            return
        added = self.host.call(
            self.host.book.calendar.add_event,
            self.day,
            self.title_field.text(),
            self.time_field.text(),
        )
        if added is not None:
            self.host.say(f"Added “{added.title}” on {long_date(added.day)}.")
            self.accept()
