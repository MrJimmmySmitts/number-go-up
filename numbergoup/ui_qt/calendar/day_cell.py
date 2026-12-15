"""A day in the full calendar's month (Qt): its date, then its events and notes.

A cell shows as many lines as :data:`MOST_LINES`, cut short with an ellipsis
when too long for the cell, and "+2 more" for the rest. Below the date it marks
the duties still due (○), the tasks done (✓) and the journal (✎). Clicking an
event's line picks the day and opens the event, to change or delete it (a
right-click offers the same, and a quick delete); clicking anywhere else picks
the day.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.calendar import CalendarDay
from numbergoup.domain.events import Event
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.elided import ElidedLabel
from numbergoup.ui_qt.widgets.tip import card

MOST_LINES = 4
"""How many events and notes a cell lists before it says how many more."""


EVENT_HINT = "Click to change or delete it; right-click for more."

CellLine = tuple[str, Event | None]
"""A line in a cell: its text, and the event it shows (``None`` for a note)."""


def cell_lines(day: CalendarDay) -> tuple[list[CellLine], int]:
    """Return the lines a cell lists for ``day`` (text, and its event if any), and how many more.

    Events come first, each with its time if it has one, then notes as bullets.
    """
    lines: list[CellLine] = [(f"{e.time} {e.title}" if e.time else e.title, e) for e in day.events]
    lines += [(f"• {note.text}", None) for note in day.notes]
    if len(lines) <= MOST_LINES:
        return lines, 0
    return lines[: MOST_LINES - 1], len(lines) - MOST_LINES + 1


def day_marks(day: CalendarDay) -> str:
    """Return the marks for what's read from elsewhere: duties due, tasks done, the journal."""
    marks = []
    if day.due:
        marks.append(f"○{len(day.due)}")
    if day.done:
        marks.append(f"✓{len(day.done)}")
    if day.bullets:
        marks.append("✎")
    return " ".join(marks)


def day_tip(day: CalendarDay, lines: list[CellLine], palette: Palette) -> str:
    """Return a cell's tooltip: the date, what's on, then what its marks mean."""
    marks = []
    if day.due:
        marks.append(f"○ {len(day.due)} weekly {'duty' if len(day.due) == 1 else 'duties'} due")
    if day.done:
        marks.append(f"✓ {len(day.done)} {'task' if len(day.done) == 1 else 'tasks'} done")
    if day.bullets:
        marks.append("✎ Written in the journal")
    shown = [text for text, _event in lines] or ["Nothing on yet."]
    return card(
        palette,
        f"{day.day:%A %d %B}",
        kind="Day",
        details=(*shown, *marks),
        hint="Click to see the day, or an event to change it.",
    )


class DayCell(QFrame):
    """One day of the month: the date, its marks, then its events and notes.

    It sends :attr:`picked` with its day when clicked, then :attr:`event_opened`
    with the event if the click was on an event's line; a right-click on one
    sends :attr:`event_menu` with the point on the screen.
    """

    picked = Signal(date)
    event_opened = Signal(object)
    event_menu = Signal(QPoint, object)

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Build an empty cell in ``palette``; :meth:`show_day` fills it."""
        super().__init__(parent)
        self._palette = palette
        self.day: date | None = None
        self.setObjectName("dayCell")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(60, 56)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        box.setSpacing(SPACE_XS)
        top = QHBoxLayout()
        top.setSpacing(4)
        self.number = QLabel("")
        self.number.setObjectName("dayNumber")
        self.marks = QLabel("")
        self.marks.setObjectName("faint")
        top.addWidget(self.number)
        top.addStretch(1)
        top.addWidget(self.marks)
        box.addLayout(top)
        self.lines = [ElidedLabel() for _ in range(MOST_LINES)]
        self.entries: list[Event | None] = [None] * MOST_LINES
        for line in self.lines:
            box.addWidget(line)
        box.addStretch(1)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)

    def show_day(self, day: CalendarDay, *, month: int, today: date, picked: date) -> None:
        """Show ``day``, faint if it's outside ``month``, marked if it's today or picked."""
        self.day = day.day
        self.number.setText(str(day.day.day))
        self.marks.setText(day_marks(day))
        lines, more = cell_lines(day)
        shown: list[CellLine] = [*lines, (f"+{more} more", None)] if more else lines
        self.entries = [entry for _text, entry in shown] + [None] * (MOST_LINES - len(shown))
        for label, line in zip(self.lines, [*shown, *[None] * MOST_LINES], strict=False):
            label.setVisible(line is not None)
            if line is not None:
                text, entry = line
                label.setText(text)
                label.setToolTip(self._event_tip(entry) if entry else "")
                name = "cellEvent" if entry else "cellNote"
                if label.objectName() != name:
                    label.setObjectName(name)
                    set_kind(label)
        self.setToolTip(day_tip(day, lines, self._palette))
        wanted = (day.day.month != month, day.day == today, day.day == picked)
        if (self.property("other"), self.property("today"), self.property("picked")) != wanted:
            set_kind(self, other=wanted[0], today=wanted[1], picked=wanted[2])
            set_kind(self.number, today=wanted[1])

    def texts(self) -> list[str]:
        """Return the lines showing (for tests)."""
        return [label.text() for label in self.lines if not label.isHidden()]

    def _event_tip(self, event: Event) -> str:
        when = event.time or "All day"
        return card(self._palette, event.title, kind="Event", details=(when,), hint=EVENT_HINT)

    def event_at(self, point: QPoint) -> Event | None:
        """Return the event whose line is at ``point`` (in the cell), if any."""
        for label, entry in zip(self.lines, self.entries, strict=True):
            if entry is not None and label.isVisible() and label.geometry().contains(point):
                return entry
        return None

    def _menu(self, point: QPoint) -> None:
        entry = self.event_at(point)
        if entry is not None:
            self.event_menu.emit(self.mapToGlobal(point), entry)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Pick the cell's day, then open the event clicked, if any."""
        if event.button() == Qt.MouseButton.LeftButton and self.day is not None:
            entry = self.event_at(event.position().toPoint())
            self.picked.emit(self.day)
            if entry is not None:
                self.event_opened.emit(entry)
        super().mouseReleaseEvent(event)
