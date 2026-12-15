"""A row of choice buttons, one of them on: the Mini view's Daily to Yearly, and Challenges."""

from __future__ import annotations

import functools

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QWidget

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
    ) -> None:
        """Make the switch with ``current`` on (the board's views, unless ``names`` are given)."""
        super().__init__(parent)
        names = names if names is not None else VIEW_NAMES
        tips = tips if tips is not None else VIEW_TIPS
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE_XS)
        self._group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in names.items():
            button = QPushButton(label)
            button.setToolTip(tips.get(key, label))
            button.setCheckable(True)
            set_kind(button, kind="choice", size="small")
            button.clicked.connect(functools.partial(self._clicked, key))
            self._group.addButton(button)
            row.addWidget(button)
            self.buttons[key] = button
        self.show_view(current)

    def show_view(self, key: str) -> None:
        """Turn ``key``'s button on."""
        self.buttons[key].setChecked(True)

    def _clicked(self, key: str, _checked: bool = False) -> None:
        self.chosen.emit(key)
