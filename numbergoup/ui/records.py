"""The records window: personal bests, streaks and tallies."""

from __future__ import annotations

import functools
import tkinter as tk
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.text import short_date
from numbergoup.ui.theme import rarity_colour
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.progress_bar import ProgressBar
from numbergoup.ui.widgets.scroll_list import ScrollList

if TYPE_CHECKING:
    from numbergoup.ui.host import RecordsHost


class RecordsWindow(tk.Toplevel):
    """Personal bests, streaks and tallies."""

    def __init__(self, app: RecordsHost) -> None:
        """Open the window."""
        super().__init__(app.root)
        self._app = app
        px = app.theme.px
        self.title(f"{APP_NAME} · Records")
        self.geometry(f"{px(560)}x{px(680)}")
        self.minsize(px(460), px(420))
        self.protocol("WM_DELETE_WINDOW", app.close_records)
        self._build()

    def rebuild(self) -> None:
        """Redraw after a theme change."""
        self._build()

    def _build(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        palette, px = self._app.palette, self._app.theme.px
        self.configure(bg=palette.bg)
        card = Panel(
            self, self._app.theme, bg=palette.bg, fill=palette.surface, outline=palette.border,
            radius=16, padx=18, pady=16, shadow=True,
        )  # fmt: skip
        card.pack(fill="both", expand=True, padx=px(14), pady=px(14))
        self._list = ScrollList(card.inner, palette.surface)
        self._list.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the current data."""
        palette, fonts, px = self._app.palette, self._app.fonts, self._app.theme.px
        surface = palette.surface
        listing = self._list
        listing.clear()
        records = self._app.book.progress.records()
        today = self._app.book.today()

        def when(day: date | None) -> str:
            return "—" if day is None else ("today" if day == today else short_date(day))

        tk.Label(
            listing.inner, text="Records", font=fonts.heading, bg=surface, fg=palette.text,
            anchor="w",
        ).pack(fill="x", padx=px(4), pady=(0, px(10)))  # fmt: skip
        self._done_today()
        self._heading("PERSONAL BESTS")
        ongoing = records.longest_streak and records.current_streak == records.longest_streak
        cards = [
            ("CURRENT STREAK", str(records.current_streak), "days", f"best {records.longest_streak}"),
            ("LONGEST STREAK", str(records.longest_streak), "days",
             "still going" if ongoing else f"ended {when(records.longest_streak_end)}"),
            ("BEST DAY", f"{records.best_day_xp:,}", "XP", when(records.best_day_xp_date)),
            ("BUSIEST DAY", str(records.best_day_tasks), "tasks", when(records.best_day_tasks_date)),
            ("JOURNAL BEST", str(records.best_journal), "bullets", when(records.best_journal_date)),
            ("TASKS LOGGED", f"{records.total_logged:,}", "all time",
             f"{records.by_rarity[Rarity.LEGENDARY]} legendary"),
        ]  # fmt: skip
        grid = tk.Frame(listing.inner, bg=surface)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="record")
        grid.columnconfigure(1, weight=1, uniform="record")
        for index, (label, value, unit, detail) in enumerate(cards):
            card = Panel(
                grid, self._app.theme, bg=surface, fill=palette.field, outline=palette.border,
                radius=14, padx=14, pady=10, fit="y",
            )  # fmt: skip
            card.grid(
                row=index // 2, column=index % 2, sticky="ew",
                padx=(0, px(6)) if index % 2 == 0 else (px(6), 0), pady=(0, px(10)),
            )  # fmt: skip
            tk.Label(
                card.inner, text=label, font=fonts.tiny_bold, bg=palette.field, fg=palette.faint
            ).pack(anchor="w")
            line = tk.Frame(card.inner, bg=palette.field)
            line.pack(anchor="w")
            tk.Label(line, text=value, font=fonts.title, bg=palette.field, fg=palette.text).pack(
                side="left"
            )
            tk.Label(
                line, text=" " + unit, font=fonts.small, bg=palette.field, fg=palette.muted
            ).pack(side="left", anchor="s", pady=(0, px(6)))
            tk.Label(
                card.inner, text=detail, font=fonts.small, bg=palette.field, fg=palette.muted
            ).pack(anchor="w")

        self._heading("TOP STREAKS")
        if not records.top_streaks:
            self._note("Log a task two days running to start a streak.")
        for task, best, current in records.top_streaks:
            row = tk.Frame(listing.inner, bg=surface)
            row.pack(fill="x", padx=px(4), pady=px(3))
            tone = rarity_colour(task.rarity, palette)
            tk.Label(
                row, text=task.title, font=fonts.body_bold, bg=surface,
                fg=palette.text if task.rarity is Rarity.COMMON else tone, anchor="w",
            ).pack(side="left")  # fmt: skip
            tk.Label(
                row, text=f"best {best}", font=fonts.small_bold, bg=surface, fg=palette.text
            ).pack(side="right")
            if current:
                tk.Label(
                    row, text=f"▲ now {current}   ", font=fonts.small, bg=surface,
                    fg=palette.amber,
                ).pack(side="right")  # fmt: skip

        self._heading("LOOT TALLY")
        most = max(records.by_rarity.values()) or 1
        for rarity in reversed(Rarity):
            self._bar_row(
                rarity.label, records.by_rarity[rarity], most, rarity_colour(rarity, palette)
            )
        self._heading("FAVOURITE CATEGORIES")
        ranked = sorted(records.by_category.items(), key=lambda item: -item[1])[:6]
        if not ranked:
            self._note("Log some tasks to see where your time goes.")
        for category, count in ranked:
            self._bar_row(category.label, count, ranked[0][1], palette.primary)

    def _done_today(self) -> None:
        """List today's finished tasks (they've left the task lists), each with Undo."""
        palette, fonts, px = self._app.palette, self._app.fonts, self._app.theme.px
        surface = palette.surface
        done = self._app.book.tasks.completed_today()
        total = sum(item.xp for item in done)
        self._heading(f"DONE TODAY  ·  {len(done)}  ·  +{total:,} XP" if done else "DONE TODAY")
        if not done:
            self._note("Tasks you complete today show up here (and leave the task lists).")
            return
        for item in done:
            task = item.task
            row = tk.Frame(self._list.inner, bg=surface)
            row.pack(fill="x", padx=px(4), pady=px(3))
            tone = rarity_colour(task.rarity, palette)
            tk.Label(
                row, text=f"{item.logged_at:%H:%M}", font=fonts.small, bg=surface,
                fg=palette.faint, width=6, anchor="w",
            ).pack(side="left")  # fmt: skip
            tk.Label(
                row, text=task.title, font=fonts.body_bold, bg=surface,
                fg=palette.text if task.rarity is Rarity.COMMON else tone, anchor="w",
            ).pack(side="left")  # fmt: skip
            Chip(
                row, self._app.theme, "Undo", bg=surface, fill=surface, fg=palette.muted,
                outline=palette.border, hover_fill=palette.hover, font=fonts.small_bold,
                command=functools.partial(self._app.undo_task, task.id),
                padx=9, pady=3, radius=8,
            ).pack(side="right")  # fmt: skip
            tk.Label(
                row, text=f"+{item.xp} XP   ", font=fonts.small_bold, bg=surface, fg=tone
            ).pack(side="right")

    def _heading(self, text: str) -> None:
        px = self._app.theme.px
        tk.Label(
            self._list.inner, text=text, font=self._app.fonts.tiny_bold,
            bg=self._app.palette.surface, fg=self._app.palette.faint, anchor="w",
        ).pack(fill="x", padx=px(4), pady=(px(14), px(6)))  # fmt: skip

    def _note(self, text: str) -> None:
        tk.Label(
            self._list.inner, text=text, font=self._app.fonts.small,
            bg=self._app.palette.surface, fg=self._app.palette.faint, anchor="w",
        ).pack(fill="x", padx=self._app.theme.px(4))  # fmt: skip

    def _bar_row(self, label: str, count: int, most: int, colour: str) -> None:
        palette, fonts, px = self._app.palette, self._app.fonts, self._app.theme.px
        surface = palette.surface
        row = tk.Frame(self._list.inner, bg=surface)
        row.pack(fill="x", padx=px(4), pady=px(3))
        tk.Label(
            row, text=label, font=fonts.small_bold, bg=surface, fg=colour, width=20, anchor="w"
        ).pack(side="left")
        bar = ProgressBar(row, self._app.theme, bg=surface, width=220, height=8, colour=colour)
        bar.pack(side="left", padx=(px(6), px(10)))
        bar.set(count / (most or 1))
        tk.Label(row, text=str(count), font=fonts.small_bold, bg=surface, fg=palette.text).pack(
            side="left"
        )
