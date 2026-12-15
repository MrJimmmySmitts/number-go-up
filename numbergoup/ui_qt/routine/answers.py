"""The answers given to one survey question so far, before they're added as tasks.

Each answer is a row: its title, a day picker if the question is about weekly
tasks (or a monthly day or yearly date, saying when it's first due), and a button to
take it out again.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.domain.routine import Plan, describe_start
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.service.routine import Answer
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.windows.dated_picker import pick_dated

EMPTY = "Nothing yet. Type an answer above, or pick some of the ideas below."
PICK_DAY = "Pick another day of the month"
PICK_DATE = "Pick another date"


@dataclass(frozen=True)
class Dating:
    """What a monthly or yearly answer's date button needs from the page."""

    colours: Callable[[], Palette]
    """The current palette, for the picker window."""
    today: Callable[[], date]
    """Today, to say when the answer is first due."""


class AnswerRow(QWidget):
    """One answer: its title, its day or date (if it has one) and a remove button."""

    def __init__(
        self,
        answer: Answer,
        plan: Plan,
        on_remove: Callable[[str], None],
        dating: Dating | None = None,
    ) -> None:
        """Show ``answer``, with a day picker for a weekly ``plan``, a date for a dated one."""
        super().__init__()
        self.title = answer.title
        self.plan = plan
        self.weekday: int | None = answer.weekdays if plan is Plan.WEEKLY else None
        self.dated = answer.dated
        self._dating = dating
        box = QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        label = QLabel(f"•  {self.title}")
        label.setObjectName("strong")
        box.addWidget(label, 1)
        self.day_button: QPushButton | None = None
        if self.weekday is not None:
            self.day_button = QPushButton("")
            set_kind(self.day_button, kind="picker")
            menu = QMenu(self.day_button)
            for index, name in enumerate(WEEKDAY_NAMES):
                action = QAction(name, menu)
                action.triggered.connect(functools.partial(self.set_day, 1 << index))
                menu.addAction(action)
            self.day_button.setMenu(menu)
            box.addWidget(self.day_button)
            self._show_day()
        self.date_button: QPushButton | None = None
        if plan in (Plan.MONTHLY, Plan.YEARLY) and dating is not None:
            self.date_button = QPushButton("")
            set_kind(self.date_button, kind="picker")
            self.date_button.setToolTip(PICK_DATE if plan is Plan.YEARLY else PICK_DAY)
            self.date_button.clicked.connect(lambda _checked=False: self.pick_date())
            box.addWidget(self.date_button)
            self._show_date()
        self.remove = QPushButton("✕")
        set_kind(self.remove, kind="ghost")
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

    def pick_date(self) -> None:
        """Ask for another day of the month, or another date."""
        if self._dating is None:
            return
        yearly = self.plan is Plan.YEARLY
        chosen = pick_dated(self.window(), self._dating.colours(), yearly=yearly,
                            current=self.dated)  # fmt: skip
        if chosen is not None:
            self.dated = chosen
            self._show_date()

    def _show_date(self) -> None:
        if self.date_button is not None and self._dating is not None:
            self.date_button.setText(describe_start(self.dated, self._dating.today()))

    def answer(self) -> Answer:
        """Return it as an answer to add."""
        return Answer(self.title, self.weekday or 0, self.dated)


class AnswerList(QWidget):
    """The answers to one question, in the order they were given."""

    changed = Signal()
    """Emitted when an answer is added or taken out."""

    def __init__(self, dating: Dating | None = None) -> None:
        """Start with no answers; ``dating`` lets monthly and yearly answers pick dates."""
        super().__init__()
        self._dating = dating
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

    def add(self, answer: Answer, plan: Plan = Plan.NOW_AND_THEN) -> bool:
        """Add an answer to a ``plan`` question (unless it's there); return whether it was."""
        title = " ".join(answer.title.split())
        if not title or title.casefold() in self.titles():
            return False
        row = AnswerRow(replace(answer, title=title), plan, self.remove, self._dating)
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
