"""What's on the picked day (Qt): your events, the duties due, the tasks done, the journal.

Events can be added at the bottom (a time, if any, and a title) and changed or
deleted from their right-click menu. A day with journal bullets links to them.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.calendar import CalendarDay
from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.domain.events import Event
from numbergoup.domain.text import long_date
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.date_picker import DatePicker

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarHost

NOTHING_ON = "Nothing on this day yet."


class EventRow(QLabel):
    """One event: its time and title, with a menu to change or delete it."""

    def __init__(self, event: Event, menu: Callable[[QPoint, Event], None]) -> None:
        """Show ``event``; a right-click calls ``menu`` with the point and the event."""
        super().__init__(f"◆  {event.time or 'All day'}   {event.title}")
        self.entry = event
        self.setWordWrap(True)
        self.setToolTip("Right-click to change or delete")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda point: menu(self.mapToGlobal(point), self.entry)
        )


class DayAgenda(QWidget):
    """The picked day: a heading, what's on it, and a row to add an event."""

    def __init__(self, host: CalendarHost, parent: QWidget | None = None) -> None:
        """Build the agenda; :meth:`show_day` fills it."""
        super().__init__(parent)
        self.host = host
        self.day: CalendarDay | None = None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        self.heading = QLabel("")
        self.heading.setObjectName("small")
        box.addWidget(self.heading)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        self._rows = QVBoxLayout(holder)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(4)
        self._rows.addStretch(1)
        scroll.setWidget(holder)
        box.addWidget(scroll, 1)

        adding = QHBoxLayout()
        adding.setSpacing(6)
        self.time_field = QLineEdit()
        self.time_field.setPlaceholderText("Time")
        self.time_field.setToolTip("Such as 9:30 or 7pm; empty for all day")
        self.time_field.setMaxLength(8)
        self.time_field.setFixedWidth(64)
        self.title_field = QLineEdit()
        self.title_field.setPlaceholderText("Add an event…")
        self.title_field.setMaxLength(MAX_TITLE_LENGTH)
        for field in (self.time_field, self.title_field):
            field.returnPressed.connect(self.add)
        adding.addWidget(self.time_field)
        adding.addWidget(self.title_field, 1)
        box.addLayout(adding)

    def show_day(self, day: CalendarDay) -> None:
        """Show what's on ``day``."""
        self.day = day
        self.heading.setText(long_date(day.day).upper())
        while self._rows.count() > 1:  # all but the stretch at the end
            item = self._rows.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        rows: list[QWidget] = [EventRow(event, self.event_menu) for event in day.events]
        rows += [self._line(f"○  {title}", "faint") for title in day.due]
        rows += [self._line(f"✓  {title}", "") for title in day.done]
        if day.bullets:
            plural = "s" if day.bullets != 1 else ""
            link = QPushButton(f"✎  {day.bullets} bullet{plural} in the journal")
            set_kind(link, kind="link")
            link.clicked.connect(lambda _checked=False: self.host.show_journal_day(day.day))
            rows.append(link)
        if not rows:
            rows.append(self._line(NOTHING_ON, "faint"))
        for index, row in enumerate(rows):
            self._rows.insertWidget(index, row)

    @staticmethod
    def _line(text: str, name: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        if name:
            label.setObjectName(name)
        return label

    def rows(self) -> list[QWidget]:
        """Return the rows shown, in order (for tests and keyboard focus)."""
        found = []
        for index in range(self._rows.count() - 1):
            item = self._rows.itemAt(index)
            widget = item.widget() if item is not None else None
            if widget is not None:
                found.append(widget)
        return found

    # ----- adding and changing events -----

    def add(self) -> None:
        """Add the typed event to the day; keep what was typed if it can't be added."""
        if self.day is None or not self.title_field.text().strip():
            return
        book = self.host.book
        added = self.host.call(
            book.calendar.add_event, self.day.day, self.title_field.text(), self.time_field.text()
        )
        if added is not None:
            self.title_field.clear()
            self.time_field.clear()

    def event_menu(self, point: QPoint, event: Event) -> None:
        """Offer renaming, retiming, moving or deleting ``event``."""
        menu = QMenu(self)
        for label, command in (
            ("Rename…", lambda: self.rename(event)),
            ("Change the time…", lambda: self.retime(event)),
            ("Move to another day…", lambda: self.move_event(event)),
            ("Delete", lambda: self.delete(event)),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        menu.exec(point)

    def change(self, event: Event, *, day: date, title: str, time: str) -> None:
        """Save ``event`` with a new day, title and time (the service checks them)."""
        self.host.call(self.host.book.calendar.change_event, event.id, day, title, time)

    def rename(self, event: Event) -> None:
        """Ask for a new title."""
        title, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Rename event", "Title:", text=event.title
        )
        if ok:
            self.change(event, day=event.day, title=title, time=event.time)

    def retime(self, event: Event) -> None:
        """Ask for a new time (empty for all day)."""
        time, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Change the time", "Time (empty for all day):",
            text=event.time,
        )  # fmt: skip
        if ok:
            self.change(event, day=event.day, title=event.title, time=time)

    def move_event(self, event: Event) -> None:
        """Ask for another day on a calendar."""
        picker = DatePicker(
            self.host.dialog_parent(), self.host.colours, selected=event.day,
            today=self.host.book.today(), title="MOVE TO",
        )  # fmt: skip
        day = picker.ask(self.mapToGlobal(self.heading.geometry().bottomLeft()))
        if day is not None and day != event.day:
            self.change(event, day=day, title=event.title, time=event.time)

    def delete(self, event: Event) -> None:
        """Take ``event`` off the calendar."""
        if self.host.call(self.host.book.calendar.delete_event, event.id) is not None:
            self.host.say(f"Deleted “{event.title}”.")
