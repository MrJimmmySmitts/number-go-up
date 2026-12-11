"""The mini window (Qt): the phone's Town Square on the desktop, plus a way back to full view.

The mini window and the phone show the same screen, read from the same data
(:mod:`numbergoup.pocket`), so what works on one works the same on the other: a top
bar with the profile and its coin, the character (level, XP bar, today, the stats),
today's journal with a box to add to it, a box to add a task, the board's Daily /
Weekly / Challenges switch, rows held to complete, and Done today with Undo.

What the phone doesn't need: **Full view**, back to the full window; and, under ⋮,
pinning on top and the corner of the screen it sits in. Its close button quits the
app, like the full window's.
"""

from __future__ import annotations

import contextlib
import re
from dataclasses import replace
from typing import TYPE_CHECKING, TypeVar

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import (
    CORNER_L,
    CORNER_M,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
    TITLE_LARGE,
    TITLE_SMALL,
    roles,
)
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.corner import Corner
from numbergoup.domain.progress import Progress
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, Skill, suggest_skills
from numbergoup.palette import rarity_colour, stat_colour
from numbergoup.pocket.board import DAILY, WEEKLY, board_of, view_or_daily
from numbergoup.pocket.today import Today, TodayTask, today_of
from numbergoup.pocket.words import (
    ADD_JOURNAL,
    ADD_TASK,
    ALL_DONE_DAILY,
    ALL_DONE_DUTIES,
    NEW_SET,
    NEW_SET_TIP,
    NO_CHALLENGES,
    NO_DUTIES,
    summary_text,
)
from numbergoup.ui_qt.character import CHARACTER_NAME, DEFAULT_NAME
from numbergoup.ui_qt.gallery.adventurers import ViewSwitch
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.emblem_view import EmblemView
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.ui_qt.widgets.tip import item as tip_item
from numbergoup.ui_qt.windows.mini_rows import MiniRow, badge, done_row, waiting_row
from numbergoup.wording.coin import coin_text
from numbergoup.wording.item_cards import coin_card, level_card, stat_card

if TYPE_CHECKING:
    from numbergoup.domain.tasks import TaskState
    from numbergoup.pocket.board import WeekDuty
    from numbergoup.ui_qt.host import MiniHost

DEFAULT_SIZE = QSize(380, 720)
"""About a phone's shape."""
MARGIN = 12
STATUS_MS = 6000
SIZE_SETTING = "mini.size"
ON_TOP_SETTING = "mini.on_top"
CORNER_SETTING = "mini.corner"
VIEW_SETTING = "mini.board.view"
"""The mini window's own board view, as the phone keeps its own."""
FULL_VIEW = "⤢ Full view"
STATS_A_ROW = 3
W = TypeVar("W", bound=QWidget)


def named(widget: W, name: str) -> W:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


class MiniWindow(QWidget):
    """The phone's Town Square in a small window beside your work."""

    def __init__(self, host: MiniHost) -> None:
        """Create the window (the caller shows it) and place it in its corner."""
        super().__init__(None, Qt.WindowType.Window)
        self.host = host
        self._book = host.book
        self.setWindowTitle(f"{APP_NAME} mini")
        self.setMinimumSize(320, 420)
        self.setObjectName("page")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        saved = self._book.setting(SIZE_SETTING, "")
        if isinstance(saved, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", saved):
            width, height = (int(part) for part in saved.split("x"))
            self.resize(width, height)
        else:
            self.resize(DEFAULT_SIZE)
        self.on_top = bool(self._book.setting(ON_TOP_SETTING, True))
        self.corner = Corner.TOP_RIGHT
        with contextlib.suppress(ValueError):
            self.corner = Corner(self._book.setting(CORNER_SETTING, Corner.TOP_RIGHT.value))
        self._apply_on_top()
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._clear_status)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._content: QWidget | None = None
        self.rebuild()

    # ----- building -----

    def rebuild(self) -> None:
        """Redraw in the current palette (after a theme change, too)."""
        palette = self.host.colours
        self.setStyleSheet(stylesheet(palette))
        if self._content is not None:
            self._layout.removeWidget(self._content)
            self._content.deleteLater()
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self._top_bar())
        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setAutoFillBackground(False)
        box.addWidget(self._scroll, 1)
        self.status = named(QLabel(""), "status")
        self.status.setContentsMargins(SPACE_M, SPACE_XS, SPACE_M, SPACE_S)
        box.addWidget(self.status)
        self.journal_field = QLineEdit()
        self.journal_field.setPlaceholderText(ADD_JOURNAL)
        self.journal_field.returnPressed.connect(self.add_journal)
        self.quick_add = QLineEdit()
        self.quick_add.setPlaceholderText(f"＋  {ADD_TASK}")
        self.quick_add.returnPressed.connect(self.add)
        self._layout.addWidget(content)
        self._content = content
        self.refresh()

    def _top_bar(self) -> QWidget:
        """The phone's top bar: the profile's name, its coin, **Full view** and ⋮."""
        palette = self.host.colours
        bar = named(QFrame(), "miniBar")
        bar.setStyleSheet(
            f"QFrame#miniBar {{ background: {palette.surface};"
            f" border-bottom: 1px solid {palette.border}; }}"
        )
        row = QHBoxLayout(bar)
        row.setContentsMargins(SPACE_M, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        name = QLabel(str(self._book.setting(CHARACTER_NAME, DEFAULT_NAME)))
        name.setStyleSheet(f"font-size: {TITLE_SMALL.size}px; font-weight: 600;")
        row.addWidget(name, 1)
        self.coin = QLabel("")
        self.coin.setStyleSheet(f"font-weight: 600; color: {palette.amber};")
        row.addWidget(self.coin)
        self.full = QPushButton(FULL_VIEW)
        set_kind(self.full, kind="primary", size="small")
        self.full.clicked.connect(lambda _checked=False: self.host.close_mini())
        row.addWidget(self.full)
        self.more = QPushButton("⋮")
        set_kind(self.more, kind="ghost", size="small")
        self.more.setToolTip(
            card(palette, "More", details=("Pin on top, and where the window sits",))
        )
        self.more.clicked.connect(lambda _checked=False: self._more_menu())
        row.addWidget(self.more)
        return bar

    def refresh(self) -> None:
        """Redraw from the current data."""
        book, palette = self._book, self.host.colours
        today = today_of(book)
        self.coin.setText(coin_text(book.coin.balance()))
        coins = coin_text(book.coin.balance())
        self.coin.setToolTip(tip_item(palette, replace(coin_card(), title=f"{coins} to spend")))
        states = {state.task.id: state for state in book.tasks.states()}
        holder = named(QWidget(), "galleryInner")
        column = QVBoxLayout(holder)
        column.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        column.setSpacing(SPACE_S)
        column.addWidget(self._character(today))
        column.addWidget(self._journal(today))
        column.addWidget(self.quick_add)
        view = self.view()
        switch = ViewSwitch(view)
        for button in switch.buttons.values():  # share the width, whatever it is
            button.setMinimumWidth(0)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        switch.chosen.connect(self.choose)
        column.addWidget(switch)
        if view == DAILY:
            rows = self._daily(today, states)
        elif view == WEEKLY:
            rows = self._weekly(states)
        else:
            rows = self._challenges(states)
        for row in rows:
            column.addWidget(row)
        if today.done:
            column.addWidget(self._heading("Done today"))
            for item in today.done:
                column.addWidget(done_row(item, palette, self.undo))
        column.addStretch(1)
        # The two fields live on between redraws (what's typed stays): the new page has
        # taken them already, so the old one can go.
        old = self._scroll.takeWidget()
        self._scroll.setWidget(holder)
        if old is not None:
            old.deleteLater()

    # ----- the parts, as the phone has them -----

    def _character(self, today: Today) -> QWidget:
        palette = self.host.colours
        card = named(QFrame(), "miniCharacter")
        card.setStyleSheet(
            f"QFrame#miniCharacter {{ background: {palette.primary_soft};"
            f" border-radius: {CORNER_L}px; }}"
        )
        box = QVBoxLayout(card)
        box.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        box.setSpacing(SPACE_S)
        level = QLabel(f"Level {today.level}  ·  {today.title}")
        level.setStyleSheet(f"font-size: {TITLE_LARGE.size}px; font-weight: 700;")
        level.setWordWrap(True)
        box.addWidget(level)
        bar = named(QProgressBar(), "goal")
        bar.setTextVisible(False)
        bar.setRange(0, 1000)
        bar.setValue(round(today.fraction * 1000))
        levelled = tip_item(palette, level_card(self._book.progress.character()))
        level.setToolTip(levelled)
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
        return card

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
        emblem.setMinimumHeight(16)
        row.addWidget(emblem)
        words = QLabel(f"{skill.short} {progress.level}")
        words.setStyleSheet(
            f"background: transparent; font-weight: 700; color: {stat_colour(skill, palette)};"
        )
        row.addWidget(words)
        return chip

    def _journal(self, today: Today) -> QWidget:
        palette = self.host.colours
        card = named(QFrame(), "card")
        box = QVBoxLayout(card)
        box.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        box.setSpacing(SPACE_S)
        tier = today.journal_tier
        heading = QLabel(f"Journal  ·  {tier.label}" if tier else "Journal")
        colour = rarity_colour(tier, palette) if tier else palette.muted
        heading.setStyleSheet(f"font-weight: 600; color: {colour};")
        box.addWidget(heading)
        for text in today.journal:
            bullet = QLabel(f"•  {text}")
            bullet.setWordWrap(True)
            bullet.setTextFormat(Qt.TextFormat.PlainText)
            box.addWidget(bullet)
        box.addWidget(self.journal_field)
        return card

    def _heading(self, text: str) -> QLabel:
        """A section's banner, as the phone's: the name in the highlight over a line of it."""
        palette = self.host.colours
        label = QLabel(text)
        label.setStyleSheet(
            f"color: {palette.primary}; background: {roles(palette).banner};"
            f" border-bottom: 1px solid {palette.primary}; font-size: {TITLE_SMALL.size}px;"
            f" font-weight: 600; padding: {SPACE_S}px {SPACE_M}px;"
            f" border-top-left-radius: {CORNER_M}px; border-top-right-radius: {CORNER_M}px;"
        )
        return label

    def _note(self, text: str) -> QLabel:
        label = named(QLabel(text), "small")
        label.setWordWrap(True)
        return label

    def _held(self, item: TodayTask, states: dict[int, TaskState]) -> list[QWidget]:
        state = states.get(item.task_id)
        return [] if state is None else [MiniRow(self.host, item, state)]

    def _daily(self, today: Today, states: dict[int, TaskState]) -> list[QWidget]:
        if not today.duties and not today.daily:
            return [self._note(ALL_DONE_DAILY)]
        rows: list[QWidget] = []
        for heading, items in (("Duties today", today.duties), ("Daily", today.daily)):
            if items:
                rows.append(self._heading(heading))
                for item in items:
                    rows += self._held(item, states)
        return rows

    def _weekly(self, states: dict[int, TaskState]) -> list[QWidget]:
        board = board_of(self._book)
        if not board.week:
            return [self._note(ALL_DONE_DUTIES if board.any_duties else NO_DUTIES)]
        palette = self.host.colours
        rows: list[QWidget] = []
        for duty in board.week:
            if duty.due:
                rows.append(waiting_row(duty, palette, self.not_yet))
            else:
                rows.append(badge(duty.badge, palette.primary, palette))
                rows += self._held(duty.task, states)
        return rows

    def _challenges(self, states: dict[int, TaskState]) -> list[QWidget]:
        board = board_of(self._book)
        rows: list[QWidget] = []
        for item in board.challenges:
            rows += self._held(item, states)
        new_set = QPushButton(f"🎲  {NEW_SET}")
        set_kind(new_set, kind="secondary", size="small")
        new_set.setToolTip(card(self.host.colours, NEW_SET, details=(NEW_SET_TIP,)))
        new_set.clicked.connect(lambda _checked=False: self.new_set())
        return [*(rows or [self._note(NO_CHALLENGES)]), new_set]

    def rows(self) -> list[MiniRow]:
        """Return the task rows showing now."""
        holder = self._scroll.widget()
        return [] if holder is None else holder.findChildren(MiniRow)

    # ----- actions -----

    def view(self) -> str:
        """Return the board's view in this window (one of the three), at first Daily."""
        return view_or_daily(self._book.setting(VIEW_SETTING, None))

    def choose(self, view: str) -> None:
        """Switch the board to ``view`` and remember it."""
        self.host.call(self._book.set_setting, VIEW_SETTING, view_or_daily(view))
        self.refresh()

    def _clear_status(self) -> None:
        self.status.setText("")

    def say(self, message: str, *, error: bool = False) -> None:
        """Show a short message at the foot, as the phone's toast."""
        self.status.setText(message)
        set_kind(self.status, error=error)
        self._status_timer.start(STATUS_MS)

    def add(self) -> None:
        """Add the quick-add text as a common daily task, guessing its stats (as the phone)."""
        text = self.quick_add.text()
        skills = suggest_skills(text) or (DEFAULT_SKILL,)
        if self.host.call(self._book.tasks.add, text, Rarity.COMMON, skills) is not None:
            self.quick_add.clear()
            self.say("Added.")

    def add_journal(self) -> None:
        """Add the journal box's text as a bullet on today's journal."""
        text = self.journal_field.text().strip()
        if not text:
            return
        book = self._book
        entries = book.journal.entries_on(book.today())
        after = entries[-1].id if entries else None
        if self.host.call(book.journal.add, book.today(), text, after) is not None:
            self.journal_field.clear()

    def undo(self, item: TodayTask) -> None:
        """Take back today's completion of ``item``."""
        self.host.undo_task(item.task_id)

    def new_set(self) -> None:
        """Deal a new set of today's challenges."""
        if self.host.call(self._book.challenges.reroll) is not None:
            self.say("A new set of challenges.")

    def not_yet(self, duty: WeekDuty) -> None:
        """Say why a duty can't be done today."""
        self.say(f"{duty.task.title} {duty.due}.")

    def _more_menu(self) -> None:
        menu = QMenu(self)
        pin = menu.addAction("Pin on top")
        pin.setCheckable(True)
        pin.setChecked(self.on_top)
        pin.triggered.connect(lambda _checked=False: self.toggle_on_top())
        corner = menu.addAction(f"Position: {self.corner.label}")
        corner.triggered.connect(lambda _checked=False: self.cycle_corner())
        menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def toggle_on_top(self) -> None:
        """Pin the window above others, or not."""
        self.on_top = not self.on_top
        self.host.call(self._book.set_setting, ON_TOP_SETTING, self.on_top)
        self._apply_on_top()
        self.show()

    def _apply_on_top(self) -> None:
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.on_top)

    def cycle_corner(self) -> None:
        """Move to the next corner of the screen (or leave it where it is)."""
        self.corner = self.corner.next()
        self.host.call(self._book.set_setting, CORNER_SETTING, self.corner.value)
        self.place_in_corner()

    def place_in_corner(self) -> None:
        """Move to the chosen corner of the screen."""
        if self.corner is Corner.FREE:
            return
        screen = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        frame = self.frameGeometry()
        x = screen.left() + MARGIN
        y = screen.top() + MARGIN
        if self.corner in (Corner.TOP_RIGHT, Corner.BOTTOM_RIGHT):
            x = screen.right() - frame.width() - MARGIN
        if self.corner in (Corner.BOTTOM_LEFT, Corner.BOTTOM_RIGHT):
            y = screen.bottom() - frame.height() - MARGIN
        self.move(QPoint(max(x, screen.left()), max(y, screen.top())))

    def size_text(self) -> str:
        """Return the window's size as ``WIDTHxHEIGHT``."""
        return f"{self.width()}x{self.height()}"

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Closing the mini window quits the app, as closing the full one does."""
        super().closeEvent(event)
        self.host.quit_from_mini()
