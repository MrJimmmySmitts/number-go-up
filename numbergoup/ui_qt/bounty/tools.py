"""The Bounty Board's tools column (Qt): finding tasks and adding them.

Search and the category and rarity filters narrow the task list beside it. Below
them are the ways to add tasks that were the Add tasks panel's: a new task of
your own, the routine survey (all seven questions, or one), and starting fresh.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.palette import rarity_colour
from numbergoup.ui_qt.start_fresh import start_fresh
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.icons import dot_icon

if TYPE_CHECKING:
    from numbergoup.ui_qt.bounty.task_list import TaskList
    from numbergoup.ui_qt.host import BoardHost

SEARCH_DELAY_MS = 220


class ToolsColumn(QWidget):
    """Search, filters, and the ways to add tasks, working on ``tasks`` (the list beside it)."""

    def __init__(self, host: BoardHost, tasks: TaskList, parent: QWidget | None = None) -> None:
        """Build the tools, showing the list's filters as they are."""
        super().__init__(parent)
        self.host = host
        self.tasks = tasks
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)

        self._timer = QTimer(self)  # owned by the column: never fires after it's gone
        self._timer.setSingleShot(True)
        self._timer.setInterval(SEARCH_DELAY_MS)
        self._timer.timeout.connect(self.search_now)
        box.addWidget(_caption("FIND"))
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.textEdited.connect(lambda _text: self._timer.start())
        self.search.returnPressed.connect(self.search_now)
        box.addWidget(self.search)
        self.category_button = self._button("", self._choose_category, "picker")
        self.category_button.setToolTip("Show one category's tasks")
        box.addWidget(self.category_button)
        self.rarity_button = self._button("", self._choose_rarity, "picker")
        self.rarity_button.setToolTip("Show one rarity's tasks")
        box.addWidget(self.rarity_button)

        box.addSpacing(SPACE_XS)
        box.addWidget(_caption("ADD"))
        self.new = self._button("＋ New task…", self.new_task, "primary")
        self.new.setToolTip("Add a task of your own: its rarity, stats, category and days")
        box.addWidget(self.new)
        self.survey = self._button("Routine survey", self.open_survey, "secondary")
        self.survey.setToolTip("Answer the seven questions again; it only adds what's new")
        box.addWidget(self.survey)
        self.one = self._button("One question", lambda: None, "picker")
        self.one.setToolTip("Answer just one of the survey's questions")
        menu = QMenu(self.one)
        menu.setToolTipsVisible(True)
        for question in host.book.routine.questions:
            action = QAction(question.label, menu)
            action.setToolTip(question.prompt)
            action.triggered.connect(functools.partial(self._open_question, question.key))
            menu.addAction(action)
        self.one.setMenu(menu)
        box.addWidget(self.one)
        box.addStretch(1)
        self.fresh = self._button("⟲ Start fresh…", lambda: start_fresh(host), "link")
        self.fresh.setToolTip("Clear every task and start again with the survey (it asks first)")
        box.addWidget(self.fresh)

        tasks.filters_changed.connect(self.refresh)  # the list's Clear filters, too
        self.refresh()

    @staticmethod
    def _button(text: str, command: Callable[[], object], kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind, size="small")
        button.clicked.connect(lambda _checked=False: command())
        return button

    def refresh(self) -> None:
        """Show the filters in use and how many tasks there are to search."""
        palette = self.host.colours
        size = self.host.book.tasks.catalogue_size()
        self.search.setPlaceholderText("Search…")
        self.search.setToolTip(
            f"Search all {size} task{'' if size == 1 else 's'}, daily or not;"
            " Enter searches at once"
        )
        category = self.tasks.category
        self.category_button.setText(f"{category.label if category else 'All categories'}  ▾")
        rarity = self.tasks.rarity
        if rarity is None:
            self.rarity_button.setText("Any rarity  ▾")
            self.rarity_button.setStyleSheet("")
        else:
            self.rarity_button.setText(f"●  {rarity.label}  ▾")
            self.rarity_button.setStyleSheet(f"color: {rarity_colour(rarity, palette)};")

    # ----- finding -----

    def search_now(self) -> None:
        """Narrow the list to the search text at once."""
        self._timer.stop()
        self.tasks.set_filters(self.search.text(), self.tasks.category, self.tasks.rarity)

    def set_category(self, category: Category | None, _checked: bool = False) -> None:
        """Show only ``category``'s tasks (``None`` for every category)."""
        self.tasks.set_filters(self.search.text(), category, self.tasks.rarity)

    def set_rarity(self, rarity: Rarity | None, _checked: bool = False) -> None:
        """Show only ``rarity``'s tasks (``None`` for any rarity)."""
        self.tasks.set_filters(self.search.text(), self.tasks.category, rarity)

    def _choose_category(self) -> None:
        menu = QMenu(self)
        options: list[Category | None] = [None, *Category]
        for category in options:
            action = QAction(category.label if category else "All categories", menu)
            action.setCheckable(True)
            action.setChecked(category is self.tasks.category)
            action.triggered.connect(functools.partial(self.set_category, category))
            menu.addAction(action)
            if category is None:
                menu.addSeparator()
        button = self.category_button
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _choose_rarity(self) -> None:
        palette = self.host.colours
        menu = QMenu(self)
        any_rarity = QAction("Any rarity", menu)
        any_rarity.setCheckable(True)
        any_rarity.setChecked(self.tasks.rarity is None)
        any_rarity.triggered.connect(functools.partial(self.set_rarity, None))
        menu.addAction(any_rarity)
        menu.addSeparator()
        for rarity in Rarity:
            icon = dot_icon(rarity_colour(rarity, palette))
            action = QAction(icon, f"{rarity.label}  (+{rarity.xp} XP)", menu)
            action.setCheckable(True)
            action.setChecked(rarity is self.tasks.rarity)
            action.triggered.connect(functools.partial(self.set_rarity, rarity))
            menu.addAction(action)
        button = self.rarity_button
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    # ----- adding -----

    def new_task(self) -> None:
        """Open the new task window, with the search's words and category, if any."""
        self.host.new_task(self.search.text().strip(), self.tasks.category)

    def open_survey(self) -> None:
        """Open the whole routine survey."""
        self.host.open_survey()

    def _open_question(self, key: str, _checked: bool = False) -> None:
        self.host.open_survey(key)


def _caption(text: str) -> QLabel:
    """Return a small caption over a group of tools."""
    label = QLabel(text)
    label.setObjectName("tiny")
    return label
