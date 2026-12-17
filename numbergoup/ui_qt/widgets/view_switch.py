"""A row of choice buttons, one of them on: the Mini view's Daily to Yearly, and Challenges.

A wrapping switch (``wrap=True``) keeps every label whole: when its buttons won't fit side
by side it puts them on as few rows as hold them, shared out evenly, each row filling the
width. Mini view needs it, since its narrowest width can't hold five labels in a row.
"""

from __future__ import annotations

import functools

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_XS
from numbergoup.pocket.board import CHALLENGES, DAILY, MONTHLY, VIEW_NAMES, WEEKLY, YEARLY
from numbergoup.ui_qt.style import set_kind

VIEW_TIPS = {
    DAILY: "Today's daily tasks",
    WEEKLY: "This week's duties, each on its day",
    MONTHLY: "This month's tasks, each on its day of the month",
    YEARLY: "This year's tasks, each on its date",
    CHALLENGES: "Today's challenges: a fresh set to try",
}


class ViewSwitch(QWidget):
    """Choice buttons for ``names`` (key to label), one of them on."""

    chosen = Signal(str)

    def __init__(
        self,
        current: str,
        names: dict[str, str] | None = None,
        tips: dict[str, str] | None = None,
        parent: QWidget | None = None,
        *,
        wrap: bool = False,
    ) -> None:
        """Make the switch with ``current`` on (the board's views, unless ``names`` are given).

        ``wrap`` puts the buttons on more rows when they won't fit in one, instead of
        squeezing their labels.
        """
        super().__init__(parent)
        names = names if names is not None else VIEW_NAMES
        tips = tips if tips is not None else VIEW_TIPS
        self._wrap = wrap
        self._rows = 0
        self._group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in names.items():
            button = QPushButton(label)
            button.setToolTip(tips.get(key, label))
            button.setCheckable(True)
            set_kind(button, kind="choice", size="small")
            button.clicked.connect(functools.partial(self._clicked, key))
            self._group.addButton(button)
            self.buttons[key] = button
        if wrap:
            self._column = QVBoxLayout(self)
            self._column.setContentsMargins(0, 0, 0, 0)
            self._column.setSpacing(SPACE_XS)
            # the rows follow the width, so the layout mustn't hold it at one row's
            self._column.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self._arrange(self._rows_for(self.sizeHint().width()))
        else:
            row = QHBoxLayout(self)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(SPACE_XS)
            for button in self.buttons.values():
                row.addWidget(button)
        self.show_view(current)

    def show_view(self, key: str) -> None:
        """Turn ``key``'s button on."""
        self.buttons[key].setChecked(True)

    def _clicked(self, key: str, _checked: bool = False) -> None:
        self.chosen.emit(key)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return one row's size, every label whole."""
        if not self._wrap:
            return super().sizeHint()
        return QSize(self._row_width(list(self.buttons.values())), self._height(1))

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the size of a button a row, as narrow as a wrapping switch can be."""
        if not self._wrap:
            return super().minimumSizeHint()
        widest = max(button.sizeHint().width() for button in self.buttons.values())
        return QSize(widest, self._height(1))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Wrap the buttons again for the new width."""
        super().resizeEvent(event)
        if self._wrap and (rows := self._rows_for(event.size().width())) != self._rows:
            self._arrange(rows)

    def _shares(self, rows: int) -> list[list[QPushButton]]:
        """Share the buttons out over ``rows`` rows, the longer rows first."""
        buttons = list(self.buttons.values())
        size, extra = divmod(len(buttons), rows)
        shares, start = [], 0
        for index in range(rows):
            end = start + size + (1 if index < extra else 0)
            shares.append(buttons[start:end])
            start = end
        return shares

    def _row_width(self, row: list[QPushButton]) -> int:
        """Return how wide ``row`` is with every label whole."""
        return sum(button.sizeHint().width() for button in row) + SPACE_XS * (len(row) - 1)

    def _rows_for(self, width: int) -> int:
        """Return the fewest rows that hold every label whole in ``width``."""
        for rows in range(1, len(self.buttons)):
            if all(self._row_width(row) <= width for row in self._shares(rows)):
                return rows
        return len(self.buttons)

    def _height(self, rows: int) -> int:
        """Return how tall ``rows`` rows of buttons are."""
        tallest = max(button.sizeHint().height() for button in self.buttons.values())
        return tallest * rows + SPACE_XS * (rows - 1)

    def _arrange(self, rows: int) -> None:
        """Lay the buttons out on ``rows`` rows, each row filling the width."""
        while (item := self._column.takeAt(0)) is not None:
            old = item.layout()
            if old is not None:
                while old.takeAt(0) is not None:
                    pass
                old.deleteLater()
        for share in self._shares(rows):
            row = QHBoxLayout()
            row.setSpacing(SPACE_XS)
            for button in share:
                button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
                row.addWidget(button, 1)
            self._column.addLayout(row)
        self._rows = rows
        # The height follows the rows; fixing it tells the page around it to make room.
        self.setFixedHeight(self._height(rows))
