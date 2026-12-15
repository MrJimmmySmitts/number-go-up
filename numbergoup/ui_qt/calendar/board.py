"""The full calendar's month (Qt): the weekdays' names over six weeks of day cells.

The weekdays keep their height; the weeks share the rest, so the month fills
its page. Clicking a cell picks its day; clicking an event in it also opens the
event, to change or delete it.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S
from numbergoup.domain.calendar import WEEKS_SHOWN, CalendarDay
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.ui_qt.calendar.day_cell import DayCell


class MonthBoard(QWidget):
    """Six weeks of days, Monday first, with one picked.

    It passes on its cells' :attr:`~numbergoup.ui_qt.calendar.day_cell.DayCell.picked`,
    ``event_opened`` and ``event_menu``.
    """

    picked = Signal(date)
    event_opened = Signal(object)
    event_menu = Signal(QPoint, object)

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        """Build the empty month in ``palette``; :meth:`show_month` fills it."""
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        names = QHBoxLayout()
        names.setSpacing(SPACE_S)
        for name in WEEKDAY_NAMES:
            label = QLabel(name.upper())
            label.setObjectName("tiny")
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            label.setIndent(8)
            names.addWidget(label, 1)
        box.addLayout(names)
        grid = QGridLayout()
        grid.setSpacing(SPACE_S)
        self.cells: list[DayCell] = []
        for index in range(WEEKS_SHOWN * 7):
            cell = DayCell(palette)
            cell.picked.connect(self.picked.emit)
            cell.event_opened.connect(self.event_opened.emit)
            cell.event_menu.connect(self.event_menu.emit)
            grid.addWidget(cell, index // 7, index % 7)
            self.cells.append(cell)
        for row in range(WEEKS_SHOWN):
            grid.setRowStretch(row, 1)
        for column in range(7):
            grid.setColumnStretch(column, 1)
        box.addLayout(grid, 1)

    def show_month(self, days: list[CalendarDay], month: int, today: date, picked: date) -> None:
        """Show ``days`` (six weeks) for ``month``, marking today and the picked day."""
        for cell, day in zip(self.cells, days, strict=True):
            cell.show_day(day, month=month, today=today, picked=picked)

    def cell(self, day: date) -> DayCell | None:
        """Return the cell showing ``day``, if it's in the month shown."""
        return next((cell for cell in self.cells if cell.day == day), None)
