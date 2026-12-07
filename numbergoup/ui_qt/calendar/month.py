"""The calendar's month grid (Qt): six weeks of days, each marked with what's on it."""

from __future__ import annotations

import functools
from datetime import date

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QLabel, QPushButton, QWidget

from numbergoup.domain.calendar import WEEKS_SHOWN, CalendarDay
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.ui_qt.style import set_kind

MOST_MARKS = 3  # events marked on a day before it says how many


def day_marks(day: CalendarDay) -> str:
    """Return a day's marks: a diamond for each event, then due, done and journal counts."""
    marks = []
    if day.events:
        count = len(day.events)
        marks.append("◆" * count if count <= MOST_MARKS else f"◆{count}")
    if day.due:
        marks.append(f"○{len(day.due)}")
    if day.done:
        marks.append(f"✓{len(day.done)}")
    if day.bullets:
        marks.append("✎")
    return " ".join(marks)


def day_tip(day: CalendarDay) -> str:
    """Return a day's tooltip: what each mark stands for."""
    lines = [f"{event.time or 'All day'}  {event.title}" for event in day.events]
    if day.due:
        lines.append(f"{len(day.due)} due")
    if day.done:
        lines.append(f"{len(day.done)} done")
    if day.bullets:
        lines.append(f"{day.bullets} journal bullet{'s' if day.bullets != 1 else ''}")
    return "\n".join(lines)


class MonthGrid(QWidget):
    """Six weeks of day buttons, Monday first; one is picked at a time."""

    picked = Signal(date)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the empty grid; :meth:`show_month` fills it."""
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(2)
        for column, name in enumerate(WEEKDAY_NAMES):
            label = QLabel(name)
            label.setObjectName("faint")
            grid.addWidget(label, 0, column)
        self._group = QButtonGroup(self)
        self.cells: list[QPushButton] = []
        self.dates: list[date] = []
        for index in range(WEEKS_SHOWN * 7):
            cell = QPushButton()
            cell.setCheckable(True)
            set_kind(cell, kind="day")
            cell.clicked.connect(functools.partial(self._clicked, index))
            self._group.addButton(cell)
            grid.addWidget(cell, 1 + index // 7, index % 7)
            self.cells.append(cell)
        for row in range(1, WEEKS_SHOWN + 1):
            grid.setRowStretch(row, 1)

    def show_month(self, days: list[CalendarDay], month: int, today: date, picked: date) -> None:
        """Show ``days`` (six weeks) for ``month``, marking today and the picked day."""
        self.dates = [day.day for day in days]
        for cell, day in zip(self.cells, days, strict=True):
            marks = day_marks(day)
            cell.setText(f"{day.day.day}\n{marks}" if marks else str(day.day.day))
            cell.setToolTip(day_tip(day))
            cell.setChecked(day.day == picked)
            if (cell.property("other"), cell.property("today")) != (
                day.day.month != month,
                day.day == today,
            ):
                set_kind(cell, other=day.day.month != month, today=day.day == today)

    def _clicked(self, index: int, _checked: bool = False) -> None:
        if index < len(self.dates):
            self.picked.emit(self.dates[index])
