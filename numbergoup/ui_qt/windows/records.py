"""The records window (Qt): today's completions with undo, then every record.

The streaks, the personal bests, the Quest Board's records, the Side Quest games'
bests and the tallies, in one place (the words are :mod:`numbergoup.wording.records`').
"""

from __future__ import annotations

import functools
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XL
from numbergoup.domain.charts import Period
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.quest_records import QuestRecords
from numbergoup.domain.rarity import Rarity
from numbergoup.palette import rarity_colour
from numbergoup.shelf.records import game_records
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.bar_chart import BarChartView
from numbergoup.ui_qt.widgets.glide_bar import GlideBar
from numbergoup.ui_qt.widgets.view_switch import ViewSwitch
from numbergoup.ui_qt.windows.records_charts import add_charts, period_switch
from numbergoup.ui_qt.windows.records_parts import (
    game_rows,
    label,
    line_row,
    streak_row,
    tile_grid,
)
from numbergoup.wording import numbers as numbers_words
from numbergoup.wording import records as words
from numbergoup.wording import secrets as secret_words

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import RecordsHost


class RecordsWindow(QWidget):
    """A separate window with records; call :meth:`refresh` after changes."""

    def __init__(self, host: RecordsHost) -> None:
        """Build the window (the caller shows it)."""
        super().__init__(host.dialog_parent(), Qt.WindowType.Window)
        self.host = host
        self.setWindowTitle(f"{APP_NAME} · Records")
        self.resize(560, 680)
        self.setMinimumSize(460, 420)
        self.setObjectName("page")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        self._card = QFrame()
        self._card.setObjectName("card")
        card = QVBoxLayout(self._card)
        card.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        self.tab = numbers_words.BESTS
        self.period = Period.DAYS
        self.chart_views: list[BarChartView] = []
        top = QHBoxLayout()
        top.addWidget(label("Records", "heading"))
        top.addStretch(1)
        self.tabs = ViewSwitch(self.tab, numbers_words.TABS, numbers_words.TAB_TIPS)
        self.tabs.chosen.connect(self.show_tab)
        top.addWidget(self.tabs)
        card.addLayout(top)
        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.viewport().setAutoFillBackground(False)
        card.addWidget(self._scroll)
        outer.addWidget(self._card)
        self.rebuild()

    def rebuild(self) -> None:
        """Redraw in the current palette (after a theme change, too)."""
        self.setStyleSheet(stylesheet(self.host.colours))
        self.refresh()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Tell the main window it's closed."""
        super().closeEvent(event)
        self.host.close_records()

    # ----- content -----

    def show_tab(self, tab: str) -> None:
        """Show ``tab``: Bests, Numbers, Charts or Secrets.

        The tabs are :data:`numbergoup.wording.numbers.TABS`.
        """
        self.tab = tab if tab in numbers_words.TABS else numbers_words.BESTS
        self.tabs.show_view(self.tab)
        self.refresh()

    def refresh(self) -> None:
        """Redraw the tab showing from the current data."""
        holder = QWidget()
        holder.setObjectName("galleryInner")
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, SPACE_S, 0)
        column.setSpacing(SPACE_S)
        self._column = column
        self.chart_views = []
        if self.tab == numbers_words.NUMBERS:
            self._numbers()
        elif self.tab == numbers_words.CHARTS:
            self._charts()
        elif self.tab == numbers_words.SECRETS:
            self._secrets()
        else:
            self._bests()
        column.addStretch(1)
        old = self._scroll.takeWidget()
        self._scroll.setWidget(holder)
        if old is not None:
            old.deleteLater()

    def _numbers(self) -> None:
        """Everything counted: words written, when things get done, the app, the totals."""
        book, palette = self.host.book, self.host.colours
        numbers = book.numbers.numbers()
        self._heading(numbers_words.WORDS)
        if numbers.words.total:
            self._column.addLayout(
                tile_grid(numbers_words.word_tiles(numbers, book.today()), palette)
            )
        else:
            self._column.addWidget(label(numbers_words.NO_WORDS, "faint"))
        self._heading(numbers_words.HOURS)
        if numbers.hours.tasks:
            hours = numbers_words.hour_tiles(numbers.hours, book.today())
            self._column.addLayout(tile_grid(hours, palette))
        else:
            self._column.addWidget(label(numbers_words.NO_HOURS, "faint"))
        self._heading(numbers_words.IN_THE_APP)
        self._column.addLayout(
            tile_grid(numbers_words.usage_tiles(numbers, book.today()), palette)
        )
        self._heading(numbers_words.TOTALS)
        self._column.addLayout(tile_grid(numbers_words.total_tiles(numbers), palette))

    def show_period(self, period: Period) -> None:
        """Chart ``period``: the last 30 days, 12 months, or all time."""
        self.period = period
        self.refresh()

    def _charts(self) -> None:
        """The period to look over, then every chart for it."""
        book = self.host.book
        self._column.addWidget(period_switch(self.period, self.show_period))
        self.chart_views = add_charts(
            self._column, book.charts.charts(self.period, book.today()), self.host.colours
        )

    def _secrets(self) -> None:
        """Every secret: what found it and when, or ``???`` for one not found yet."""
        book, palette = self.host.book, self.host.colours
        found = book.secrets.found()
        self._heading(secret_words.found_text(len(found)))
        self._column.addLayout(tile_grid(secret_words.secret_tiles(found, book.today()), palette))

    def _bests(self) -> None:
        """Today's tasks done, the streaks, the bests, the Quest Board's and the games' records."""
        book, palette = self.host.book, self.host.colours
        records, quests = book.progress.records(), book.progress.quest_records()
        today = book.today()
        column = self._column
        self._done_today()
        self._heading(words.STREAKS)
        column.addLayout(tile_grid(words.streak_tiles(records, quests, today), palette))
        for heading, streaks, unit, empty in (
            (words.TASK_STREAKS, records.top_streaks, "day", words.NO_TASK_STREAKS),
            (words.WEEKLY_STREAKS, records.weekly_streaks, "week", words.NO_WEEKLY_STREAKS),
        ):
            self._heading(heading)
            if not streaks:
                column.addWidget(label(empty, "faint"))
            for task, longest, current in streaks:
                column.addLayout(streak_row(task, longest, current, unit, palette))
        self._heading(words.BESTS)
        column.addLayout(tile_grid(words.best_tiles(records, today), palette))
        self._quests(quests, today)
        self._games()

        self._heading("LOOT TALLY")
        most = max(records.by_rarity.values()) or 1
        for rarity in reversed(Rarity):
            self._bar_row(
                rarity.label, records.by_rarity[rarity], most, rarity_colour(rarity, palette)
            )
        self._heading("FAVOURITE CATEGORIES")
        ranked = sorted(records.by_category.items(), key=lambda item: -item[1])[:6]
        if not ranked:
            column.addWidget(label("Log some tasks to see where your time goes.", "faint"))
        for category, count in ranked:
            self._bar_row(category.label, count, ranked[0][1], palette.primary)

    def _quests(self, quests: QuestRecords, today: date) -> None:
        """The Quest Board's records, then the quests finished last."""
        self._heading(words.QUESTS)
        if not quests.steps_total:
            self._column.addWidget(label(words.NO_QUESTS, "faint"))
            return
        self._column.addLayout(tile_grid(words.quest_tiles(quests, today), self.host.colours))
        for title, day in quests.recent:
            self._column.addLayout(line_row(title, words.finished_text(day, today)))

    def _games(self) -> None:
        """The Side Quest games' bests at each variant, from every synced game."""
        self._heading(words.GAMES)
        games = game_records(self.host.book.arcade.scores())
        if not games:
            self._column.addWidget(label(words.NO_GAMES, "faint"))
        for game in games:
            for row in game_rows(game, self.host.colours):
                self._column.addLayout(row)

    def _done_today(self) -> None:
        """Today's finished tasks (they've left the task lists), each with Undo."""
        palette = self.host.colours
        done = self.host.book.tasks.completed_today()
        total = sum(item.xp for item in done)
        self._heading(f"DONE TODAY  ·  {len(done)}  ·  +{total:,} XP" if done else "DONE TODAY")
        if not done:
            self._column.addWidget(
                label("Tasks you complete today show up here (and leave the task lists).", "faint")
            )
            return
        for item in done:
            task = item.task
            tone = rarity_colour(task.rarity, palette)
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(label(f"{item.logged_at:%H:%M}", "faint"))
            colour = palette.text if task.rarity is Rarity.COMMON else tone
            row.addWidget(label(task.title, style=f"color: {colour}; font-weight: 600;"), 1)
            row.addWidget(
                label(f"+{item.xp} XP", style=f"color: {tone}; font-weight: 700; font-size: 9pt;")
            )
            undo = QPushButton("Undo")
            set_kind(undo, kind="ghost")
            undo.setProperty("taskId", task.id)
            undo.clicked.connect(functools.partial(self._undo, task.id))
            row.addWidget(undo)
            self._column.addLayout(row)

    def _undo(self, task_id: int, _checked: bool = False) -> None:
        self.host.undo_task(task_id)

    def undo_buttons(self) -> list[QPushButton]:
        """Return the Undo buttons showing now (for tests and tools)."""
        holder = self._scroll.widget()
        return (
            []
            if holder is None
            else [b for b in holder.findChildren(QPushButton) if b.text() == "Undo"]
        )

    def _heading(self, text: str) -> None:
        self._column.addSpacing(8)
        self._column.addWidget(label(text, "tiny"))

    def _bar_row(self, name: str, count: int, most: int, colour: str) -> None:
        row = QHBoxLayout()
        row.setSpacing(SPACE_S)
        title = label(name, style=f"color: {colour}; font-weight: 600; font-size: 9pt;")
        title.setFixedWidth(150)
        row.addWidget(title)
        bar = GlideBar(colour, self.host.colours.border, width=220, height=8)
        bar.setFixedWidth(220)
        bar.set(count / (most or 1))
        row.addWidget(bar, alignment=Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(label(str(count), "strong"))
        row.addStretch(1)
        self._column.addLayout(row)
