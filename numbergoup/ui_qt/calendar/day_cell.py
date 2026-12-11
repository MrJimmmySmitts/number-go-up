"""A day in the full calendar's month (Qt): its date, then its events and notes.

A cell shows as many lines as :data:`MOST_LINES`, cut short with an ellipsis
when too long for the cell, and "+2 more" for the rest. Below the date it marks
the duties still due (○), the tasks done (✓) and the journal (✎). Clicking the
cell picks the day.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.calendar import CalendarDay
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.elided import ElidedLabel
from numbergoup.ui_qt.widgets.tip import card

MOST_LINES = 4
"""How many events and notes a cell lists before it says how many more."""


def cell_lines(day: CalendarDay) -> tuple[list[tuple[str, bool]], int]:
    """Return the lines a cell lists for ``day`` (text, and whether a note), and how many more.

    Events come first, each with its time if it has one, then notes as bullets.
    """
    lines = [(f"{e.time} {e.title}" if e.time else e.title, False) for e in day.events]
    lines += [(f"• {note.text}", True) for note in day.notes]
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


def day_tip(day: CalendarDay, lines: list[tuple[str, bool]], palette: Palette) -> str:
    """Return a cell's tooltip: the date, what's on, then what its marks mean."""
    marks = []
    if day.due:
        marks.append(f"○ {len(day.due)} weekly {'duty' if len(day.due) == 1 else 'duties'} due")
    if day.done:
        marks.append(f"✓ {len(day.done)} {'task' if len(day.done) == 1 else 'tasks'} done")
    if day.bullets:
        marks.append("✎ Written in the journal")
    shown = [text for text, _note in lines] or ["Nothing on yet."]
    return card(
        palette,
        f"{day.day:%A %d %B}",
        kind="Day",
        details=(*shown, *marks),
        hint="Click to see the day.",
    )


class DayCell(QFrame):
    """One day of the month: the date, its marks, then its events and notes."""

    picked = Signal(date)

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
        for line in self.lines:
            box.addWidget(line)
        box.addStretch(1)

    def show_day(self, day: CalendarDay, *, month: int, today: date, picked: date) -> None:
        """Show ``day``, faint if it's outside ``month``, marked if it's today or picked."""
        self.day = day.day
        self.number.setText(str(day.day.day))
        self.marks.setText(day_marks(day))
        lines, more = cell_lines(day)
        shown = [*lines, (f"+{more} more", True)] if more else lines
        for label, line in zip(self.lines, [*shown, *[None] * MOST_LINES], strict=False):
            label.setVisible(line is not None)
            if line is not None:
                text, note = line
                label.setText(text)
                if label.objectName() != ("cellNote" if note else "cellEvent"):
                    label.setObjectName("cellNote" if note else "cellEvent")
                    set_kind(label)
        self.setToolTip(day_tip(day, lines, self._palette))
        wanted = (day.day.month != month, day.day == today, day.day == picked)
        if (self.property("other"), self.property("today"), self.property("picked")) != wanted:
            set_kind(self, other=wanted[0], today=wanted[1], picked=wanted[2])
            set_kind(self.number, today=wanted[1])

    def texts(self) -> list[str]:
        """Return the lines showing (for tests)."""
        return [label.text() for label in self.lines if not label.isHidden()]

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Pick the cell's day."""
        if event.button() == Qt.MouseButton.LeftButton and self.day is not None:
            self.picked.emit(self.day)
        super().mouseReleaseEvent(event)
