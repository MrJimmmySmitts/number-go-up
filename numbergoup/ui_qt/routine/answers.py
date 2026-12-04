"""The answers given to one survey question so far, before they're added as tasks.

Each answer is a row: its title, a day picker if the question is about weekly
tasks, and a button to take it out again.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.service.routine import Answer
from numbergoup.ui_qt.style import set_kind

EMPTY = "Nothing yet. Type an answer above, or pick some of the ideas below."


class AnswerRow(QWidget):
    """One answer: its title, its day (for a weekly task) and a remove button."""

    def __init__(self, title: str, weekday: int | None, on_remove: Callable[[str], None]) -> None:
        """Show ``title``; ``weekday`` is its day's bit, or ``None`` if it has no day."""
        super().__init__()
        self.title = title
        self.weekday = weekday
        box = QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        label = QLabel(f"•  {title}")
        label.setObjectName("strong")
        box.addWidget(label, 1)
        self.day_button: QPushButton | None = None
        if weekday is not None:
            self.day_button = QPushButton("")
            set_kind(self.day_button, kind="picker")
            self.day_button.setToolTip("The day it's usually done")
            menu = QMenu(self.day_button)
            for index, name in enumerate(WEEKDAY_NAMES):
                action = QAction(name, menu)
                action.triggered.connect(functools.partial(self.set_day, 1 << index))
                menu.addAction(action)
            self.day_button.setMenu(menu)
            box.addWidget(self.day_button)
            self._show_day()
        self.remove = QPushButton("✕")
        set_kind(self.remove, kind="ghost")
        self.remove.setToolTip("Take this answer out")
        self.remove.clicked.connect(lambda _checked=False: on_remove(self.title))
        box.addWidget(self.remove)

    def set_day(self, bit: int, _checked: bool = False) -> None:
        """Make it due on the day ``bit``."""
        self.weekday = bit
        self._show_day()

    def _show_day(self) -> None:
        if self.day_button is not None and self.weekday:
            name = WEEKDAY_NAMES[self.weekday.bit_length() - 1]
            self.day_button.setText(f"Every {name}")

    def answer(self) -> Answer:
        """Return it as an answer to add."""
        return Answer(self.title, self.weekday or 0)


class AnswerList(QWidget):
    """The answers to one question, in the order they were given."""

    changed = Signal()
    """Emitted when an answer is added or taken out."""

    def __init__(self) -> None:
        """Start with no answers."""
        super().__init__()
        self._box = QVBoxLayout(self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(4)
        self._empty = QLabel(EMPTY)
        self._empty.setObjectName("faint")
        self._box.addWidget(self._empty)
        self.rows: list[AnswerRow] = []

    def titles(self) -> set[str]:
        """Return the answers' titles, folded."""
        return {row.title.casefold() for row in self.rows}

    def add(self, title: str, weekday: int | None = None) -> bool:
        """Add an answer (unless it's there already); return whether it was added."""
        title = " ".join(title.split())
        if not title or title.casefold() in self.titles():
            return False
        row = AnswerRow(title, weekday, self.remove)
        self.rows.append(row)
        self._box.addWidget(row)
        self._empty.hide()
        self.changed.emit()
        return True

    def remove(self, title: str) -> None:
        """Take out the answer called ``title``."""
        for row in [row for row in self.rows if row.title.casefold() == title.casefold()]:
            self.rows.remove(row)
            row.hide()
            row.deleteLater()
        self._empty.setVisible(not self.rows)
        self.changed.emit()

    def clear(self) -> None:
        """Take out every answer."""
        for row in self.rows:
            row.hide()
            row.deleteLater()
        self.rows = []
        self._empty.show()
        self.changed.emit()

    def answers(self) -> list[Answer]:
        """Return the answers, to add as tasks."""
        return [row.answer() for row in self.rows]
