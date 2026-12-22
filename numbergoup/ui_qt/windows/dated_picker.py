"""The small window that picks a monthly task's day, or a yearly task's date (Qt).

A month box (yearly only) and a day box; the day box holds no more days than the
month can have (29 for February). A monthly day past a short month's end falls on
its last day (:mod:`numbergoup.domain.dated`), which the window says.
"""

from __future__ import annotations

import calendar

from arcadeshell.qt.drop_down import DropDown
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.dated import LEAP_YEAR, LONGEST_MONTH, describe_dated, is_dated
from numbergoup.ui_qt.style import set_kind, stylesheet

SHORT_MONTHS = "When there's no such day, it's due on the month's last day."
SHORTEST_MONTH = 28
LEAP_DAY = (29, 2)


class DatedPicker(QDialog):
    """Pick ``(month_day, month)``: the month is 0 for a monthly task."""

    def __init__(
        self,
        parent: QWidget | None,
        palette: Palette,
        *,
        yearly: bool,
        current: tuple[int, int] = (0, 0),
    ) -> None:
        """Build the window, on ``current`` if it's the same kind of schedule, else the 1st."""
        super().__init__(parent)
        self.yearly = yearly
        self.setWindowTitle("Yearly" if yearly else "Monthly")
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        month_day, month = current if is_dated(*current) and bool(current[1]) == yearly else (1, 1)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        heading = QLabel("REPEATS EVERY YEAR ON" if yearly else "REPEATS EVERY MONTH ON THE")
        heading.setObjectName("tiny")
        box.addWidget(heading)
        row = QHBoxLayout()
        row.setSpacing(SPACE_S)
        self.day = QSpinBox()
        self.day.setToolTip("The day of the month it's due")
        self.day.setRange(1, LONGEST_MONTH)
        self.day.setValue(month_day)
        row.addWidget(self.day)
        self.month = DropDown()
        self.month.setToolTip("The month it's due")
        self.month.addItems(list(calendar.month_name)[1:])
        self.month.setCurrentIndex(max(month, 1) - 1)
        self.month.setVisible(yearly)
        self.month.currentIndexChanged.connect(lambda _index: self._fit_days())
        row.addWidget(self.month)
        row.addStretch(1)
        box.addLayout(row)
        self.note = QLabel("")
        self.note.setObjectName("small")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        self.day.valueChanged.connect(lambda _value: self._describe())
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        for text, kind, command, tip in (
            ("Cancel", "ghost", self.reject, "Close without changing the schedule"),
            ("Set", "primary", self.accept, "Repeat the task on this day"),
        ):
            button = QPushButton(text)
            set_kind(button, kind=kind)
            button.setToolTip(tip)
            button.clicked.connect(lambda _checked=False, run=command: run())
            buttons.addWidget(button)
            button.setDefault(kind == "primary")
        box.addLayout(buttons)
        self._fit_days()

    def chosen(self) -> tuple[int, int]:
        """Return the schedule picked: ``(month_day, month)``."""
        return self.day.value(), self.month.currentIndex() + 1 if self.yearly else 0

    def _fit_days(self) -> None:
        """Hold the day box to the month's days (29 for February), when yearly."""
        if self.yearly:
            self.day.setMaximum(calendar.monthrange(LEAP_YEAR, self.month.currentIndex() + 1)[1])
        self._describe()

    def _describe(self) -> None:
        month_day, month = self.chosen()
        short = (month_day, month) == LEAP_DAY if month else month_day > SHORTEST_MONTH
        text = describe_dated(month_day, month)
        self.note.setText(f"{text}. {SHORT_MONTHS}" if short else f"{text}.")


def pick_dated(
    parent: QWidget | None, palette: Palette, *, yearly: bool, current: tuple[int, int] = (0, 0)
) -> tuple[int, int] | None:
    """Ask for a monthly day or a yearly date; return ``(month_day, month)``, or ``None``."""
    picker = DatedPicker(parent, palette, yearly=yearly, current=current)
    return picker.chosen() if picker.exec() == QDialog.DialogCode.Accepted else None
