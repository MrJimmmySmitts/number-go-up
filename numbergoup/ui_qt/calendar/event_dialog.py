"""A small window for an event (Qt): adding one, or changing or deleting one.

The Calendar panel's **+ Event** opens it on today, to add; clicking an event
wherever it shows (Coming up, the month's cells, the picked day) opens it on that
event, to change its title, day and time or to delete it. The day button opens a
calendar to pick another. The service checks what's typed: a refusal is said,
and the window stays open with what was typed. **Delete** asks to be pressed
again ("Delete it") before it deletes.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.domain.events import Event
from numbergoup.domain.text import long_date
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarHost

DELETE = "Delete"
DELETE_AGAIN = "Delete it"


class EventDialog(QDialog):
    """An event's title, day (today unless picked) and time (empty for all day).

    Given an ``event``, it changes that event (and can delete it); otherwise it adds one.
    """

    def __init__(self, host: CalendarHost, day: date, event: Event | None = None) -> None:
        """Build the window: a new event on ``day``, or ``event`` to change."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.entry = event
        self.day = event.day if event else day
        palette = host.colours
        self.setWindowTitle("Change event" if event else "New event")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        label = QLabel("CHANGE EVENT" if event else "NEW EVENT")
        label.setObjectName("tiny")
        box.addWidget(label)
        self.title_field = QLineEdit(event.title if event else "")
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
        self.time_field = QLineEdit(event.time if event else "")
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
        box.addLayout(self._buttons())
        for field in (self.title_field, self.time_field):
            field.returnPressed.connect(self.save)
        self._show_day()

    def _buttons(self) -> QHBoxLayout:
        buttons = QHBoxLayout()
        buttons.setSpacing(SPACE_S)
        self.delete_button = QPushButton(DELETE)
        self.delete_button.setToolTip("Take it off the calendar (press again to be sure)")
        set_kind(self.delete_button, kind="danger")
        self.delete_button.clicked.connect(lambda _checked=False: self.delete())
        self.delete_button.setVisible(self.entry is not None)
        buttons.addWidget(self.delete_button)
        buttons.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setToolTip("Close without saving" if self.entry else "Close without adding it")
        set_kind(cancel, kind="secondary")
        cancel.clicked.connect(lambda _checked=False: self.reject())
        self.save_button = QPushButton("Save" if self.entry else "Add event")
        self.save_button.setToolTip("Save the changes" if self.entry else "Add it to the calendar")
        set_kind(self.save_button, kind="primary")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(lambda _checked=False: self.save())
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)
        return buttons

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

    def save(self) -> None:
        """Add or change the event and close; keep the window open if it can't be saved."""
        if not self.title_field.text().strip():
            self.title_field.setFocus()
            return
        calendar = self.host.book.calendar
        title, time = self.title_field.text(), self.time_field.text()
        if self.entry is None:
            saved = self.host.call(calendar.add_event, self.day, title, time)
            said = "Added"
        else:
            saved = self.host.call(calendar.change_event, self.entry.id, self.day, title, time)
            said = "Changed"
        if saved is not None:
            self.host.say(f"{said} “{saved.title}” on {long_date(saved.day)}.")
            self.accept()

    def delete(self) -> None:
        """Ask to be pressed again, then delete the event and close."""
        if self.entry is None:
            return
        if self.delete_button.text() != DELETE_AGAIN:
            self.delete_button.setText(DELETE_AGAIN)
            return
        gone = self.host.call(self.host.book.calendar.delete_event, self.entry.id)
        if gone is not None:
            self.host.say(f"Deleted “{gone.title}”.")
            self.accept()
