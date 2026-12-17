"""The mini window's Tasks page: the phone's Town Square, from the character to Done today.

The character (level, XP bar, today, the stats), then the Bounty Board: a box to add a
task, the board's Daily / Weekly / Monthly / Yearly / Challenges switch, rows held to
complete, and Done today with Undo, read from the same data as the phone
(:mod:`numbergoup.pocket`). Each folds, as on the phone: the character to its level line
(the arrow beside it), the board to its banner. The folds are the mini window's own
(:data:`FOLDED_SETTING`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import CORNER_L, CORNER_M, SPACE_M, SPACE_S, SPACE_XS, TITLE_LARGE
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, Skill, suggest_skills
from numbergoup.palette import stat_colour
from numbergoup.pocket.board import CHALLENGES, DAILY, board_of, view_or_daily
from numbergoup.pocket.square import BOARD, CHARACTER
from numbergoup.pocket.today import Today, TodayTask, today_of
from numbergoup.pocket.words import (
    ADD_TASK,
    ALL_DONE_DAILY,
    NEW_SET,
    NEW_SET_TIP,
    NO_CHALLENGES,
    empty_list,
    summary_text,
)
from numbergoup.square.fold import folded_of, to_stored, toggled
from numbergoup.ui_qt.bounty.suggestions import suggestion_rows
from numbergoup.ui_qt.square.fold_bar import fold_arrow
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.emblem_view import EmblemView
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.ui_qt.widgets.tip import item as tip_item
from numbergoup.ui_qt.widgets.view_switch import ViewSwitch
from numbergoup.ui_qt.windows.mini_parts import FoldHeading, heading, named, note
from numbergoup.ui_qt.windows.mini_rows import MiniRow, badge, done_row, waiting_row
from numbergoup.wording.item_cards import level_card, stat_card

if TYPE_CHECKING:
    from collections.abc import Callable

    from numbergoup.domain.progress import Progress
    from numbergoup.domain.tasks import TaskState
    from numbergoup.pocket.board import WeekDuty
    from numbergoup.ui_qt.host import MiniHost

VIEW_SETTING = "mini.board.view"
"""The mini window's own board view, as the phone keeps its own."""
STATS_A_ROW = 3
FOLDED_SETTING = "mini.folded"
"""The mini window's folded sections, as the phone keeps its own."""
SECTIONS = (CHARACTER, BOARD)
BOARD_TITLE = "Bounty Board"


class MiniTasks(QScrollArea):
    """Today's tasks, scrolling: add one, see the character, hold one to complete it."""

    def __init__(self, host: MiniHost, say: Callable[[str], None]) -> None:
        """Build the page; ``say`` shows a short message in the window."""
        super().__init__()
        self.host = host
        self._book = host.book
        self._say = say
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.quick_add = QLineEdit()
        self.quick_add.setToolTip("Type a task and press Enter to add it")
        self.quick_add.setPlaceholderText(f"＋  {ADD_TASK}")
        self.quick_add.returnPressed.connect(self.add)
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the current data."""
        book, palette = self._book, self.host.colours
        today = today_of(book)
        states = {state.task.id: state for state in book.tasks.states()}
        holder = named(QWidget(), "galleryInner")
        column = QVBoxLayout(holder)
        column.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        column.setSpacing(SPACE_S)
        folded = self.folded()
        column.addWidget(self._character(today, folded=CHARACTER in folded))
        board = FoldHeading(
            BOARD_TITLE, palette, folded=BOARD in folded, on_click=lambda: self.fold(BOARD)
        )
        column.addWidget(board)
        column.addWidget(self.quick_add)  # (always in the page, so it lives on: see below)
        self.quick_add.setVisible(BOARD not in folded)
        if BOARD not in folded:
            self._board(column, today, states)
        column.addStretch(1)
        # The quick-add box lives on between redraws (what's typed stays): the new page
        # has taken it already, so the old one can go.
        old = self.takeWidget()
        self.setWidget(holder)
        if old is not None:
            old.deleteLater()

    def _board(self, column: QVBoxLayout, today: Today, states: dict[int, TaskState]) -> None:
        """Add the board's switch, its rows and Done today to ``column``."""
        palette = self.host.colours
        view = self.view()
        switch = ViewSwitch(view)
        for button in switch.buttons.values():  # share the width, whatever it is
            button.setMinimumWidth(0)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        switch.chosen.connect(self.choose)
        column.addWidget(switch)
        if view == DAILY:
            rows = self._daily(today, states)
        elif view == CHALLENGES:
            rows = self._challenges(states)
        else:
            rows = self._duties(view, states)
        for row in rows:
            column.addWidget(row)
        if today.done:
            column.addWidget(heading("Done today", palette))
            for item in today.done:
                column.addWidget(done_row(item, palette, self.undo))

    # ----- the parts, as the phone has them -----

    def _character(self, today: Today, *, folded: bool) -> QWidget:
        palette = self.host.colours
        frame = named(QFrame(), "miniCharacter")
        frame.setStyleSheet(
            f"QFrame#miniCharacter {{ background: {palette.primary_soft};"
            f" border-radius: {CORNER_L}px; }}"
        )
        box = QVBoxLayout(frame)
        box.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        box.setSpacing(SPACE_S)
        level = QLabel(f"Level {today.level}  ·  {today.title}")
        level.setStyleSheet(f"font-size: {TITLE_LARGE.size}px; font-weight: 700;")
        level.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(level, 1)
        top.addWidget(
            fold_arrow(folded, palette, lambda: self.fold(CHARACTER)),
            0,
            Qt.AlignmentFlag.AlignTop,
        )
        box.addLayout(top)
        levelled = tip_item(palette, level_card(self._book.progress.character()))
        level.setToolTip(levelled)
        if folded:
            return frame
        bar = named(QProgressBar(), "goal")
        bar.setTextVisible(False)
        bar.setRange(0, 1000)
        bar.setValue(round(today.fraction * 1000))
        bar.setToolTip(levelled)
        box.addWidget(bar)
        summary = named(QLabel(summary_text(today)), "small")
        summary.setWordWrap(True)
        box.addWidget(summary)
        if today.stats:
            chips = QGridLayout()  # three to a row, so they fit a narrow window
            chips.setSpacing(SPACE_XS)
            for index, skill in enumerate(Skill):
                chip = self._stat_chip(skill, today.stats[skill])
                chips.addWidget(chip, index // STATS_A_ROW, index % STATS_A_ROW)
            box.addLayout(chips)
        return frame

    def _stat_chip(self, skill: Skill, progress: Progress) -> QWidget:
        palette = self.host.colours
        chip = named(QFrame(), "miniStat")
        chip.setStyleSheet(
            f"QFrame#miniStat {{ background: {palette.surface}; border-radius: {CORNER_M}px; }}"
        )
        chip.setToolTip(tip_item(palette, stat_card(skill, progress)))
        row = QHBoxLayout(chip)
        row.setContentsMargins(SPACE_S, SPACE_XS, SPACE_S, SPACE_XS)
        row.setSpacing(SPACE_XS)
        emblem = EmblemView(palette, (skill,))
        emblem.setFixedSize(16, 16)
        row.addWidget(emblem)
        words = QLabel(f"{skill.short} {progress.level}")
        words.setStyleSheet(
            f"background: transparent; font-weight: 700; color: {stat_colour(skill, palette)};"
        )
        row.addWidget(words)
        return chip

    def _held(
        self, item: TodayTask, states: dict[int, TaskState], late: str = ""
    ) -> list[QWidget]:
        state = states.get(item.task_id)
        return [] if state is None else [MiniRow(self.host, item, state, late)]

    def _daily(self, today: Today, states: dict[int, TaskState]) -> list[QWidget]:
        if not today.duties and not today.daily:
            more = suggestion_rows(self.host) if today.done else []
            return [note(ALL_DONE_DAILY), *more]
        rows: list[QWidget] = []
        for title, items in (("Duties today", today.duties), ("Daily", today.daily)):
            if items:
                rows.append(heading(title, self.host.colours))
                for item in items:
                    rows += self._held(item, states)
        return rows

    def _duties(self, view: str, states: dict[int, TaskState]) -> list[QWidget]:
        """Return the Weekly, Monthly or Yearly view's rows (``view``)."""
        duties, any_at_all = board_of(self._book).duties(view)
        if not duties:
            return [note(empty_list(view, any_at_all))]
        palette = self.host.colours
        rows: list[QWidget] = []
        for duty in duties:
            if duty.due:
                rows.append(waiting_row(duty, palette, self.not_yet))
            else:
                colour = palette.red if duty.late else palette.primary
                rows.append(badge(duty.badge, colour, palette))
                rows += self._held(duty.task, states, duty.late)
        return rows

    def _challenges(self, states: dict[int, TaskState]) -> list[QWidget]:
        board = board_of(self._book)
        rows: list[QWidget] = []
        for challenge in board.challenges:
            rows += self._held(challenge, states)
        new_set = QPushButton(f"🎲  {NEW_SET}")
        set_kind(new_set, kind="secondary", size="small")
        new_set.setToolTip(card(self.host.colours, NEW_SET, details=(NEW_SET_TIP,)))
        new_set.clicked.connect(lambda _checked=False: self.new_set())
        return [*(rows or [note(NO_CHALLENGES)]), new_set]

    def rows(self) -> list[MiniRow]:
        """Return the task rows showing now."""
        holder = self.widget()
        return [] if holder is None else holder.findChildren(MiniRow)

    # ----- actions -----

    def folded(self) -> frozenset[str]:
        """Return the sections folded on this page."""
        return folded_of(self._book.setting(FOLDED_SETTING, []), SECTIONS)

    def fold(self, section: str) -> None:
        """Fold ``section`` (one of :data:`SECTIONS`), or open it; remember it, and redraw."""
        folds = toggled(self.folded(), section) & frozenset(SECTIONS)
        self.host.call(self._book.set_setting, FOLDED_SETTING, to_stored(folds))
        self.refresh()

    def view(self) -> str:
        """Return the board's view on this page (one of five), at first Daily."""
        return view_or_daily(self._book.setting(VIEW_SETTING, None))

    def choose(self, view: str) -> None:
        """Switch the board to ``view`` and remember it."""
        self.host.call(self._book.set_setting, VIEW_SETTING, view_or_daily(view))
        self.refresh()

    def add(self) -> None:
        """Add the quick-add text as a common daily task, guessing its stats (as the phone)."""
        text = self.quick_add.text()
        skills = suggest_skills(text) or (DEFAULT_SKILL,)
        if self.host.call(self._book.tasks.add, text, Rarity.COMMON, skills) is not None:
            self.quick_add.clear()
            self._say("Added.")

    def undo(self, item: TodayTask) -> None:
        """Take back today's completion of ``item``."""
        self.host.undo_task(item.task_id)

    def new_set(self) -> None:
        """Deal a new set of today's challenges."""
        if self.host.call(self._book.challenges.reroll) is not None:
            self.host.sounds.play("dice")
            self._say("A new set of challenges.")

    def not_yet(self, duty: WeekDuty) -> None:
        """Say why a duty can't be done today."""
        self._say(f"{duty.task.title} {duty.due}.")
