"""The records window (Qt): today's completions with undo, personal bests, streaks and tallies."""

from __future__ import annotations

import functools
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, SPACE_XL
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.text import short_date
from numbergoup.palette import rarity_colour
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.glide_bar import GlideBar

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import RecordsHost


def label(text: str, name: str = "", style: str = "") -> QLabel:
    """Return a label with an object name (for the stylesheet) or its own style."""
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    if style:
        widget.setStyleSheet(style)
    return widget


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

    def refresh(self) -> None:
        """Redraw from the current data."""
        book, palette = self.host.book, self.host.colours
        records = book.progress.records()
        today = book.today()
        holder = QWidget()
        holder.setObjectName("galleryInner")
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, SPACE_S, 0)
        column.setSpacing(SPACE_S)
        self._column = column

        def when(day: date | None) -> str:
            return "—" if day is None else ("today" if day == today else short_date(day))

        column.addWidget(label("Records", "heading"))
        self._done_today()
        self._heading("PERSONAL BESTS")
        ongoing = records.longest_streak and records.current_streak == records.longest_streak
        cards = [
            ("CURRENT STREAK", str(records.current_streak), "days",
             f"best {records.longest_streak}"),
            ("LONGEST STREAK", str(records.longest_streak), "days",
             "still going" if ongoing else f"ended {when(records.longest_streak_end)}"),
            ("BEST DAY", f"{records.best_day_xp:,}", "XP", when(records.best_day_xp_date)),
            ("BUSIEST DAY", str(records.best_day_tasks), "tasks",
             when(records.best_day_tasks_date)),
            ("JOURNAL BEST", str(records.best_journal), "bullets",
             when(records.best_journal_date)),
            ("TASKS LOGGED", f"{records.total_logged:,}", "all time",
             f"{records.by_rarity[Rarity.LEGENDARY]} legendary"),
        ]  # fmt: skip
        grid = QGridLayout()
        grid.setSpacing(SPACE_S)
        for index, (title, value, unit, detail) in enumerate(cards):
            tile = QFrame()
            tile.setObjectName("tile")
            tile.setStyleSheet(
                f"QFrame#tile {{ background: {palette.field}; border: 1px solid {palette.border};"
                f" border-radius: {CORNER_M}px; }}"
            )
            box = QVBoxLayout(tile)
            box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
            box.setSpacing(0)
            box.addWidget(label(title, "tiny"))
            line = QHBoxLayout()
            line.setSpacing(4)
            line.addWidget(label(value, "appTitle"))
            line.addWidget(label(unit, "small"), alignment=Qt.AlignmentFlag.AlignBottom)
            line.addStretch(1)
            box.addLayout(line)
            box.addWidget(label(detail, "small"))
            grid.addWidget(tile, index // 2, index % 2)
        column.addLayout(grid)

        self._heading("TOP STREAKS")
        if not records.top_streaks:
            column.addWidget(label("Log a task two days running to start a streak.", "faint"))
        for task, best, current in records.top_streaks:
            row = QHBoxLayout()
            tone = rarity_colour(task.rarity, palette)
            colour = palette.text if task.rarity is Rarity.COMMON else tone
            row.addWidget(label(task.title, style=f"color: {colour}; font-weight: 600;"), 1)
            if current:
                row.addWidget(
                    label(f"▲ now {current}", style=f"color: {palette.amber}; font-size: 9pt;")
                )
            row.addWidget(label(f"best {best}", "strong"))
            column.addLayout(row)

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
        column.addStretch(1)

        old = self._scroll.takeWidget()
        self._scroll.setWidget(holder)
        if old is not None:
            old.deleteLater()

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
