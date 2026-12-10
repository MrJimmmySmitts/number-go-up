"""A pop-up month calendar (Qt), with some days shaded (for example, days with journal entries)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from PySide6.QtCore import QDate, QPoint, Qt
from PySide6.QtGui import QColor, QTextCharFormat
from PySide6.QtWidgets import QCalendarWidget, QDialog, QLabel, QVBoxLayout, QWidget
from sketchkit.palette import Palette, mix

from numbergoup.design import CORNER_M, SPACE_S


def to_qdate(day: date) -> QDate:
    """Convert a date for Qt."""
    return QDate(day.year, day.month, day.day)


def from_qdate(day: QDate) -> date:
    """Convert a date from Qt."""
    return date(day.year(), day.month(), day.day())


class DatePicker(QDialog):
    """A small calendar that closes on a pick, Escape, or a click outside."""

    def __init__(
        self,
        parent: QWidget,
        colours: Palette,
        *,
        selected: date | None,
        today: date,
        title: str = "",
        highlights: Mapping[date, str] | None = None,
    ) -> None:
        """Build the calendar; ``highlights`` shades each day in its colour."""
        super().__init__(parent, Qt.WindowType.Popup)
        self.picked: date | None = None
        self.setStyleSheet(
            f"QDialog {{ background: {colours.surface}; border: 1px solid {colours.border};"
            f" border-radius: {CORNER_M}px; }}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        if title:
            label = QLabel(title)
            label.setObjectName("tiny")
            box.addWidget(label)
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(False)
        self.calendar.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )
        self.calendar.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.calendar.setSelectedDate(to_qdate(selected or today))
        for day, colour in (highlights or {}).items():
            shade = QTextCharFormat()
            shade.setBackground(QColor(mix(colours.surface, colour, 0.3)))
            shade.setForeground(QColor(colours.text))
            self.calendar.setDateTextFormat(to_qdate(day), shade)
        marked = self.calendar.dateTextFormat(to_qdate(today))
        marked.setFontWeight(700)
        marked.setForeground(QColor(colours.primary))
        self.calendar.setDateTextFormat(to_qdate(today), marked)
        self.calendar.clicked.connect(self._pick)
        self.calendar.activated.connect(self._pick)
        box.addWidget(self.calendar)

    def _pick(self, day: QDate) -> None:
        self.picked = from_qdate(day)
        self.accept()

    def ask(self, at: QPoint) -> date | None:
        """Show the calendar at the screen point ``at``; return the day picked, if any."""
        self.adjustSize()
        self.move(at)
        self.exec()
        return self.picked
