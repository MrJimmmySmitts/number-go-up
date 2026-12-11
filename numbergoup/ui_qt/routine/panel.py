"""The Add tasks panel: the routine survey (whole or one question), own tasks, a fresh start."""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QBoxLayout, QFrame, QLabel, QMenu, QPushButton, QWidget

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XL
from numbergoup.ui_qt.start_fresh import start_fresh
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.banner import with_banner

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import RoutineHost

BLURB = (
    "Answer a few questions about your routine and pick the tasks that fit it."
    " Only new tasks are added."
)


class RoutinePanel(QFrame):
    """The compact way into the routine survey, for the Town Square's grid."""

    def __init__(self, host: RoutineHost, parent: QWidget | None = None) -> None:
        """Build the panel."""
        super().__init__(parent)
        self.host = host
        self.setObjectName("card")
        box = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
        box.setSpacing(8)
        top = with_banner(self, box)
        top.setSpacing(8)
        heading = QLabel("Add tasks")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._subtitle = QLabel("")
        self._subtitle.setObjectName("faint")
        top.addWidget(self._subtitle)
        top.addStretch(1)
        self._blurb = QLabel(BLURB)
        self._blurb.setObjectName("small")
        self._blurb.setWordWrap(True)
        box.addWidget(self._blurb)

        self._buttons = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._buttons.setSpacing(SPACE_S)
        self.survey = QPushButton("Routine survey")
        self.survey.setToolTip("Answer the five questions again; it only adds what's new")
        set_kind(self.survey, kind="primary", size="small")
        self.survey.clicked.connect(lambda _checked=False: host.open_survey())
        self._buttons.addWidget(self.survey)
        self.one = QPushButton("One question  ▾")
        self.one.setToolTip("Answer just one of the survey's questions")
        set_kind(self.one, kind="picker")
        menu = QMenu(self.one)
        for question in host.book.routine.questions:
            action = QAction(question.label, menu)
            action.setToolTip(question.prompt)
            action.triggered.connect(functools.partial(self._open_question, question.key))
            menu.addAction(action)
        self.one.setMenu(menu)
        self._buttons.addWidget(self.one)
        self._buttons.addStretch(1)
        box.addLayout(self._buttons)
        self.own = QPushButton("＋ Your own task")
        self.own.setToolTip("Add a task of your own")
        set_kind(self.own, kind="link")
        self.own.clicked.connect(lambda _checked=False: host.new_task())
        self.fresh = QPushButton("⟲ Start fresh…")
        self.fresh.setToolTip("Clear every task and start again with the survey (it asks first)")
        set_kind(self.fresh, kind="link")
        self.fresh.clicked.connect(lambda _checked=False: start_fresh(host))
        links = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        links.setSpacing(SPACE_S)
        links.addWidget(self.own)
        links.addWidget(self.fresh)
        links.addStretch(1)
        box.addLayout(links)
        box.addStretch(1)
        self.refresh()

    def _open_question(self, key: str, _checked: bool = False) -> None:
        self.host.open_survey(key)

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        self._blurb.setVisible(not short or not narrow)
        self._subtitle.setVisible(not narrow)
        self._buttons.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )

    def refresh(self) -> None:
        """Show how many tasks you have."""
        count = self.host.book.tasks.catalogue_size()
        self._subtitle.setText(f"{count} task{'' if count == 1 else 's'} so far")
