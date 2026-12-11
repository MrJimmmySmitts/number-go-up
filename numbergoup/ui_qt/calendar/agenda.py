"""The picked day in the full calendar (Qt): its events, its notes, and the routine.

Events are added under their heading (a time, if any, and a title) and changed
or deleted from their right-click menu; notes are written below them
(:mod:`~numbergoup.ui_qt.calendar.notes`). Then come the duties due and the tasks
done that day, and a link to the day in the journal.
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
    QLayout,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S
from numbergoup.domain.calendar import CalendarDay, day_label
from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.domain.events import Event
from numbergoup.domain.text import long_date
from numbergoup.ui_qt.calendar.notes import DayNotes
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarPageHost

NO_EVENTS = "No events."


class EventRow(QFrame):
    """One event: its time and title, with a menu to change or delete it."""

    def __init__(
        self, event: Event, palette: Palette, menu: Callable[[QPoint, Event], None]
    ) -> None:
        """Show ``event``; a right-click calls ``menu`` with the point and the event."""
        super().__init__()
        self.entry = event
        self.setObjectName("eventRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        self.time = QLabel(event.time or "All day")
        self.time.setObjectName("upcomingMark")
        self.time.setFixedWidth(52)
        self.title = QLabel(event.title)
        self.title.setWordWrap(True)
        row.addWidget(self.time, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.title, 1)
        self.setToolTip(
            card(palette, event.title, kind="Event", hint="Right-click to change or delete it.")
        )
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda point: menu(self.mapToGlobal(point), self.entry)
        )

    def text(self) -> str:
        """Return the event as read: its time, then its title."""
        return f"{self.time.text()}  {self.title.text()}"


class DayAgenda(QScrollArea):
    """The picked day: its date, its events, its notes, and what the routine had for it."""

    def __init__(self, host: CalendarPageHost, parent: QWidget | None = None) -> None:
        """Build the agenda; :meth:`show_day` fills it."""
        super().__init__(parent)
        self.host = host
        self.day: CalendarDay | None = None
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        holder.setObjectName("cardPage")
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, 0, SPACE_S, 0)
        box.setSpacing(8)
        self.when = QLabel("")
        self.when.setObjectName("tiny")
        self.heading = QLabel("")
        self.heading.setObjectName("heading")
        self.heading.setWordWrap(True)
        box.addWidget(self.when)
        box.addWidget(self.heading)

        box.addWidget(self._section("EVENTS"))
        self._events = QVBoxLayout()
        self._events.setSpacing(4)
        box.addLayout(self._events)
        adding = QHBoxLayout()
        adding.setSpacing(SPACE_S)
        self.time_field = QLineEdit()
        self.time_field.setToolTip("When, such as 9am (optional)")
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
        self.time_field.setFixedWidth(64)
        self.title_field = QLineEdit()
        self.title_field.setToolTip("Type an event and press Enter to add it to this day")
        self.title_field.setPlaceholderText("Add an event…")
        self.title_field.setMaxLength(MAX_TITLE_LENGTH)
        for field in (self.time_field, self.title_field):
            field.returnPressed.connect(self.add)
        adding.addWidget(self.time_field)
        adding.addWidget(self.title_field, 1)
        box.addLayout(adding)

        box.addWidget(self._section("NOTES"))
        self.notes = DayNotes(host)
        box.addWidget(self.notes)

        self.routine_heading = self._section("ROUTINE")
        box.addWidget(self.routine_heading)
        self._routine = QVBoxLayout()
        self._routine.setSpacing(4)
        box.addLayout(self._routine)
        box.addStretch(1)
        box.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)  # scroll, never squeeze
        self.setWidget(holder)

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("tiny")
        label.setContentsMargins(0, 8, 0, 0)
        return label

    @staticmethod
    def _clear(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)  # gone at once, not at the next event loop
                widget.deleteLater()

    def show_day(self, day: CalendarDay) -> None:
        """Show what's on ``day``."""
        self.day = day
        self.when.setText(day_label(day.day, self.host.book.today()).upper())
        self.heading.setText(long_date(day.day))
        self._clear(self._events)
        for event in day.events:
            self._events.addWidget(EventRow(event, self.host.colours, self.event_menu))
        if not day.events:
            self._events.addWidget(self._line(NO_EVENTS, "faint"))
        self.notes.show_day(day)
        self._clear(self._routine)
        routine: list[QWidget] = [self._line(f"○  {title}", "faint") for title in day.due]
        routine += [self._line(f"✓  {title}", "") for title in day.done]
        if day.bullets:
            plural = "s" if day.bullets != 1 else ""
            link = QPushButton(f"✎  {day.bullets} bullet{plural} in the journal")
            set_kind(link, kind="link")
            link.clicked.connect(lambda _checked=False: self.open_journal(day.day))
            routine.append(link)
        for widget in routine:
            self._routine.addWidget(widget)
        self.routine_heading.setVisible(bool(routine))

    @staticmethod
    def _line(text: str, name: str) -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        if name:
            label.setObjectName(name)
        return label

    def rows(self) -> list[QWidget]:
        """Return the event rows, then the routine's rows, in order (for tests)."""
        found = []
        for layout in (self._events, self._routine):
            for index in range(layout.count()):
                item = layout.itemAt(index)
                widget = item.widget() if item is not None else None
                if widget is not None:
                    found.append(widget)
        return found

    def open_journal(self, day: date) -> None:
        """Go back to the Town Square with the journal open on ``day``."""
        self.host.close_calendar()
        self.host.show_journal_day(day)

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
        day = picker.ask(self.heading.mapToGlobal(self.heading.rect().bottomLeft()))
        if day is not None and day != event.day:
            self.change(event, day=day, title=event.title, time=event.time)

    def delete(self, event: Event) -> None:
        """Take ``event`` off the calendar."""
        if self.host.call(self.host.book.calendar.delete_event, event.id) is not None:
            self.host.say(f"Deleted “{event.title}”.")
