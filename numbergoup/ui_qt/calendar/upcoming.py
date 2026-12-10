"""The Calendar panel's Coming up list (Qt): the next days' events and notes, by day.

Each day with something on it gets a heading (Today, Tomorrow, Mon 14 Dec), then
its events (time, or All day, and title) and its notes. Clicking a line opens
the full calendar on its day.
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.calendar import CalendarDay, day_label
from numbergoup.ui_qt.widgets.elided import ElidedLabel

NOTHING_COMING = "Nothing coming up in the next two weeks."
ALL_DAY = "All day"
NOTE_MARK = "•"


class UpcomingLine(QFrame):
    """One line: an event's time (or a note's bullet) and what it is; a click opens its day."""

    clicked = Signal(date)

    def __init__(self, day: date, mark: str, text: str, *, note: bool = False) -> None:
        """Show ``mark`` (a time, All day, or a bullet) beside ``text``."""
        super().__init__()
        self.day = day
        self.setObjectName("upcomingLine")
        self.setProperty("note", note)
        self.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )  # scroll, never squeeze
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_S, SPACE_XS, SPACE_S, SPACE_XS)
        row.setSpacing(SPACE_S)
        self.mark = QLabel(mark)
        self.mark.setObjectName("upcomingMark")
        self.mark.setFixedWidth(52)
        self.label = ElidedLabel(text)
        self.label.setObjectName("upcomingText")
        self.label.setToolTip(text)
        row.addWidget(self.mark)
        row.addWidget(self.label, 1)

    def text(self) -> str:
        """Return the line as read: its mark, then what it is (for tests and tooltips)."""
        return f"{self.mark.text()}  {self.label.text()}"

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Open the line's day."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.day)
        super().mouseReleaseEvent(event)


class UpcomingList(QScrollArea):
    """The days coming up that have an event or a note, each under its heading."""

    opened = Signal(date)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the empty list; :meth:`show_days` fills it."""
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        holder.setObjectName("cardPage")
        self._rows = QVBoxLayout(holder)
        self._rows.setContentsMargins(0, 0, 4, 0)
        self._rows.setSpacing(4)
        self._rows.addStretch(1)
        self._rows.setSizeConstraint(
            QLayout.SizeConstraint.SetMinimumSize
        )  # scroll, never squeeze
        self.setWidget(holder)
        self.lines: list[UpcomingLine] = []
        self.headings: list[QLabel] = []

    def show_days(self, days: list[CalendarDay], today: date, *, most: int = 0) -> None:
        """Show ``days`` (those with something on), naming each from ``today``.

        ``most``, if given, is how many lines to show at most (for a small panel).
        """
        while self._rows.count() > 1:  # all but the stretch at the end
            item = self._rows.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)  # gone at once, not at the next event loop
                widget.deleteLater()
        self.lines, self.headings = [], []
        widgets: list[QWidget] = []
        for day in days:
            lines = [
                UpcomingLine(day.day, event.time or ALL_DAY, event.title) for event in day.events
            ]
            lines += [UpcomingLine(day.day, NOTE_MARK, n.text, note=True) for n in day.notes]
            if most:
                lines = lines[: most - len(self.lines)]
            if not lines:
                break
            heading = QLabel(day_label(day.day, today).upper())
            heading.setObjectName("upcomingDay")
            heading.setProperty("today", day.day == today)
            self.headings.append(heading)
            widgets.append(heading)
            for line in lines:
                line.clicked.connect(self.opened.emit)
            self.lines += lines
            widgets += lines
        if not widgets:
            empty = QLabel(NOTHING_COMING)
            empty.setObjectName("faint")
            empty.setWordWrap(True)
            widgets.append(empty)
        for index, widget in enumerate(widgets):
            self._rows.insertWidget(index, widget)
