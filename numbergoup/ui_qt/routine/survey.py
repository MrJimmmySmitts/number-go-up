"""The routine survey's page: one question at a time, each answer becoming a task.

A new profile opens on it. It can be run again from the Town Square's Add tasks
panel, whole or one question at a time. Answers are typed in, or picked from
the ideas (default tasks you don't have yet). Next adds the answers as tasks and
goes on; the last question's Finish (or Add, for a single question) goes back
to the Town Square. Skip, fixed at the bottom in the middle, keeps what's on the
page and leaves the rest for later. Esc goes back, except on a new profile.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_L, SPACE_M, SPACE_S, SPACE_XL, SPACE_XXL
from numbergoup.domain.routine import DEFAULT_WEEKDAY, Plan, Question
from numbergoup.service.routine import Added
from numbergoup.ui_qt.routine.answers import AnswerList
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card as tip_card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import RoutineHost

IDEA_WIDTH = 290  # pixels: a column of ideas for each this much width
MAX_IDEA_COLUMNS = 5


def idea_columns(width: int) -> int:
    """Return how many columns of ideas fit ``width`` pixels (two to five)."""
    return max(2, min(MAX_IDEA_COLUMNS, width // IDEA_WIDTH))


WELCOME = (
    "A few questions to help you recall your routine. Each answer becomes a task, so the"
    " Town Square starts out with things you actually do."
)


def named(widget: QLabel, name: str) -> QLabel:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


class SurveyPage(QWidget):
    """The routine survey, full size, in place of the Town Square's panels."""

    def __init__(self, host: RoutineHost, parent: QWidget | None = None) -> None:
        """Build the page; :meth:`start` picks the questions."""
        super().__init__(parent)
        self.host = host
        self._questions: tuple[Question, ...] = host.book.routine.questions
        self._index = 0
        self._whole = True
        self.first_run = False
        self._added = Added()
        self._idea_buttons: dict[str, tuple[str, QPushButton]] = {}
        self._idea_order: list[QPushButton] = []
        self.idea_columns = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(SPACE_M)
        self.back_to_square = QPushButton("‹ The Town Square")
        set_kind(self.back_to_square, kind="secondary")
        self.back_to_square.clicked.connect(lambda _checked=False: host.close_survey())
        top.addWidget(self.back_to_square)
        self.title = named(QLabel("Your routine"), "pageTitle")
        top.addWidget(self.title)
        top.addStretch(1)
        self.step = named(QLabel(""), "small")
        top.addWidget(self.step)
        outer.addLayout(top)

        card = QFrame()
        card.setObjectName("card")
        card_box = QVBoxLayout(card)
        card_box.setContentsMargins(SPACE_XXL, SPACE_XL, SPACE_XXL, SPACE_L)
        card_box.setSpacing(SPACE_S)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("cardPage")
        body = QVBoxLayout(inner)
        body.setContentsMargins(0, 0, 8, 0)
        body.setSpacing(SPACE_S)
        self.welcome = named(QLabel(WELCOME), "subtitle")
        self.welcome.setWordWrap(True)
        body.addWidget(self.welcome)
        self.prompt = named(QLabel(""), "pageTitle")
        self.prompt.setWordWrap(True)
        body.addWidget(self.prompt)
        self.hint = named(QLabel(""), "subtitle")
        self.hint.setWordWrap(True)
        body.addWidget(self.hint)
        body.addSpacing(4)

        entry = QHBoxLayout()
        entry.setSpacing(8)
        self.entry = QLineEdit()
        self.entry.setMaxLength(200)
        self.entry.returnPressed.connect(self.add_typed)
        entry.addWidget(self.entry, 1)
        self.add_button = QPushButton("Add")
        set_kind(self.add_button, kind="secondary")
        self.add_button.setAutoDefault(False)
        self.add_button.clicked.connect(lambda _checked=False: self.add_typed())
        entry.addWidget(self.add_button)
        body.addLayout(entry)

        body.addWidget(named(QLabel("YOUR ANSWERS"), "tiny"))
        self.answers = AnswerList()
        self.answers.changed.connect(self._paint_ideas)
        body.addWidget(self.answers)
        body.addSpacing(SPACE_S)
        self.ideas_heading = named(QLabel("IDEAS  ·  pick any that fit"), "tiny")
        body.addWidget(self.ideas_heading)
        self._ideas_holder = QWidget()
        self._ideas = QGridLayout(self._ideas_holder)
        self._ideas.setContentsMargins(0, 0, 0, 0)
        self._ideas.setSpacing(SPACE_S)
        body.addWidget(self._ideas_holder)
        body.addStretch(1)
        scroll.setWidget(inner)
        card_box.addWidget(scroll, 1)

        nav = QHBoxLayout()
        nav.setSpacing(8)
        self.back = QPushButton("‹ Back")
        set_kind(self.back, kind="ghost")
        self.back.clicked.connect(lambda _checked=False: self.go_back())
        nav.addWidget(self.back)
        nav.addStretch(1)
        self.next = QPushButton("")
        set_kind(self.next, kind="primary")
        self.next.clicked.connect(lambda _checked=False: self.go_next())
        nav.addWidget(self.next)
        card_box.addLayout(nav)
        outer.addWidget(card, 1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.skip = QPushButton("Skip for now")
        set_kind(self.skip, kind="ghost")
        self.skip.setToolTip(
            tip_card(
                host.colours,
                "Skip for now",
                details=("Keeps what's on this page and leaves the rest",),
                hint="Tasks can be added any time.",
            )
        )
        self.skip.clicked.connect(lambda _checked=False: self.skip_rest())
        bottom.addWidget(self.skip)
        bottom.addStretch(1)
        outer.addLayout(bottom)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self._escape)
        self.start()

    # ----- which questions -----

    def start(self, key: str | None = None, *, first_run: bool = False) -> None:
        """Ask every question (or just question ``key``) from the start.

        On a new profile (``first_run``) there's no way back but answering or skipping.
        """
        everything = self.host.book.routine.questions
        self._questions = tuple(q for q in everything if key is None or q.key == key)
        if not self._questions:
            raise ValueError(f"no routine question called {key!r}")
        self._whole = key is None
        self.first_run = first_run
        self._index = 0
        self._added = Added()
        self.back_to_square.setVisible(not first_run)
        self.welcome.setVisible(first_run)
        self.skip.setVisible(self._whole)
        self._show_question()

    @property
    def question(self) -> Question:
        """Return the question being asked."""
        return self._questions[self._index]

    def opened(self) -> None:
        """Freshen the ideas now the page is in view, and put the cursor in the answer box."""
        self._show_ideas()
        self.entry.setFocus()

    def refresh(self) -> None:
        """Freshen the ideas after tasks changed."""
        self._show_ideas()

    def _show_question(self) -> None:
        asked = self.question
        count = len(self._questions)
        self.title.setText("Your routine" if self._whole else asked.label)
        self.step.setText(f"Question {self._index + 1} of {count}" if count > 1 else "")
        self.prompt.setText(asked.prompt)
        self.hint.setText(asked.hint)
        self.entry.setPlaceholderText(asked.example)
        self.entry.clear()
        self.answers.clear()
        self.back.setVisible(self._index > 0)
        last = self._index == count - 1
        if not self._whole:
            self.next.setText("Add these")
        else:
            self.next.setText("Finish" if last else "Next ›")
        self._show_ideas()

    # ----- answering -----

    def _weekday(self, title: str) -> int | None:
        """Return the day a new answer starts on, or ``None`` if the question has no days."""
        if self.question.plan is not Plan.WEEKLY:
            return None
        weekday = next(
            (
                idea.item.weekday
                for idea in self.host.book.routine.ideas(self.question.key)
                if idea.title.casefold() == title.casefold()
            ),
            0,
        )
        return weekday or DEFAULT_WEEKDAY

    def add_typed(self) -> None:
        """Add what's typed in the answer box as an answer."""
        title = " ".join(self.entry.text().split())
        if not title:
            return
        if self.host.book.routine.has(title):
            self.host.say(f"You already have “{title}” in your tasks.")
            self.entry.clear()
            return
        if not self.answers.add(title, self._weekday(title)):
            self.host.say(f"“{title}” is already in your answers.")
        self.entry.clear()

    def toggle_idea(self, title: str, _checked: bool = False) -> None:
        """Add an idea as an answer, or take it out again."""
        if title.casefold() in self.answers.titles():
            self.answers.remove(title)
        else:
            self.answers.add(title, self._weekday(title))

    def _show_ideas(self) -> None:
        while self._ideas.count():
            item = self._ideas.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._idea_buttons = {}
        self._idea_order = []
        ideas = self.host.book.routine.ideas(self.question.key)
        self.ideas_heading.setVisible(bool(ideas))
        for idea in ideas:
            button = QPushButton("")
            set_kind(button, kind="choice")
            button.setCheckable(True)
            if idea.taken:
                button.setText(f"✓  {idea.title}")
                button.setEnabled(False)
            else:
                button.clicked.connect(functools.partial(self.toggle_idea, idea.title))
                self._idea_buttons[idea.title.casefold()] = idea.title, button
            self._idea_order.append(button)
        self._place_ideas()
        self._paint_ideas()

    def _place_ideas(self) -> None:
        """Lay the ideas out in as many columns as the page's width fits."""
        columns = idea_columns(self.width())
        self.idea_columns = columns
        for index, button in enumerate(self._idea_order):
            self._ideas.addWidget(button, index // columns, index % columns)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Use more columns of ideas on a wider page."""
        super().resizeEvent(event)
        if idea_columns(self.width()) != self.idea_columns and self._idea_order:
            for button in self._idea_order:
                self._ideas.removeWidget(button)
            self._place_ideas()

    def _paint_ideas(self) -> None:
        chosen = self.answers.titles()
        for folded, (title, button) in self._idea_buttons.items():
            on = folded in chosen
            button.setChecked(on)
            button.setText(f"{'✓' if on else '＋'}  {title}")

    def _save(self) -> bool:
        """Add the answers on the page as tasks; return whether that worked."""
        self.add_typed()
        answers = self.answers.answers()
        if not answers:
            return True
        added = self.host.call(self.host.book.routine.answer, self.question.key, answers)
        if added is None:
            return False
        self._added += added
        self.answers.clear()
        return True

    # ----- moving on -----

    def go_next(self) -> None:
        """Add this page's answers, then ask the next question (or finish)."""
        if not self._save():
            return
        if self._index < len(self._questions) - 1:
            self._index += 1
            self._show_question()
            self.entry.setFocus()
            return
        if self._whole:
            self.host.call(self.host.book.routine.finish)
        self._leave(self._added)

    def go_back(self) -> None:
        """Add this page's answers, then go back a question."""
        if self._index and self._save():
            self._index -= 1
            self._show_question()

    def skip_rest(self) -> None:
        """Keep this page's answers and leave the survey (a new profile gets starters)."""
        if not self._save():
            return
        starters = self.host.call(self.host.book.routine.skip)
        self._leave(self._added + starters if isinstance(starters, Added) else self._added)

    def _escape(self) -> None:
        if not self.first_run:
            self.host.close_survey()

    def _leave(self, added: Added) -> None:
        self.first_run = False
        self.host.close_survey()
        self.host.say(added.summary() + " Add more any time from the Add tasks panel.")
