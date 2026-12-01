"""UI: the always-on-top mini window."""

from __future__ import annotations

import contextlib
import re
import tkinter as tk
from typing import TYPE_CHECKING

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.corner import Corner
from numbergoup.domain.progress import character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill, suggest_skills
from numbergoup.domain.tasks import TaskState
from numbergoup.ui.hold import HoldTarget
from numbergoup.ui.theme import (
    Theme,
    mix,
    on_hover,
    rarity_colour,
    screen_work_area,
    with_descendants,
    wrap_to_width,
)
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.field import Field
from numbergoup.ui.widgets.hold_orb import HoldOrb
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.progress_bar import ProgressBar
from numbergoup.ui.widgets.scroll_list import ScrollList

if TYPE_CHECKING:
    from numbergoup.ui.host import MiniHost


class MiniRow(HoldTarget):
    """A compact task row in the mini window; hold it to complete."""

    def __init__(self, mini: MiniWindow, state: TaskState) -> None:
        """Build the row inside the mini window's list."""
        app = mini.app
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.state = state
        self.task = state.task
        colour = rarity_colour(self.task.rarity, palette)
        surface = palette.surface
        tile = Panel(
            mini.listing.inner, theme, bg=surface, fill=surface, radius=10, padx=6, pady=5,
            fit="y",
        )  # fmt: skip
        tile.pack(fill="x")
        self.orb = HoldOrb(tile.inner, theme, bg=surface, colour=colour, size=20)
        self.orb.pack(side="left", anchor="n", pady=px(1))
        column = tk.Frame(tile.inner, bg=surface)
        column.pack(side="left", fill="x", expand=True, padx=(px(10), 0))
        label = tk.Label(
            column,
            text=self.task.title,
            font=fonts.body,
            bg=surface,
            fg=palette.text if self.task.rarity is Rarity.COMMON else colour,
            anchor="w",
            justify="left",
        )
        label.pack(fill="x")
        wrap_to_width(label)
        tags = "  ".join(skill.short for skill in self.task.skills)
        extra = f"   ▲ {state.streak}" if state.streak >= 2 else ""
        tk.Label(
            column, text=f"{tags}  +{state.reward}{extra}", font=fonts.tiny_bold, bg=surface,
            fg=palette.muted, anchor="w",
        ).pack(fill="x")  # fmt: skip
        for widget in with_descendants(tile):
            widget.bind("<ButtonPress-1>", lambda _event: app.begin_hold(self))
            widget.bind("<ButtonRelease-1>", lambda _event: app.end_hold(self))
            widget["cursor"] = "hand2"
        on_hover(tile, lambda: tile.set_fill(palette.hover), lambda: tile.set_fill(surface))


class MiniWindow(tk.Toplevel):
    """A small window listing regular tasks not yet done today, with a quick-add box."""

    def __init__(self, app: MiniHost) -> None:
        """Create the window for ``app`` and place it in its corner."""
        super().__init__(app.root)
        self.app = app
        self._book = app.book
        px = app.theme.px
        self.title(f"{APP_NAME} mini")
        self.minsize(px(270), px(300))
        saved = self._book.setting("mini.size", "")
        if isinstance(saved, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", saved):
            self.geometry(saved)
        else:
            self.geometry(f"{px(330)}x{px(560)}")
        self.protocol("WM_DELETE_WINDOW", app.close_mini)
        self._on_top = bool(self._book.setting("mini.on_top", True))
        self._corner = Corner.FREE
        with contextlib.suppress(ValueError):
            self._corner = Corner(self._book.setting("mini.corner", Corner.TOP_RIGHT.value))
        self.attributes("-topmost", self._on_top)
        self._margin = px(12)
        self._status_job: str | None = None
        self._build()
        self.after(50, self._place_in_corner)

    @property
    def _theme(self) -> Theme:
        return self.app.theme

    def size_text(self) -> str:
        """Return the window's current size as ``WIDTHxHEIGHT``."""
        return f"{self.winfo_width()}x{self.winfo_height()}"

    def rebuild(self) -> None:
        """Redraw after a theme change."""
        self._build()

    def _build(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        theme = self._theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.configure(bg=palette.bg)

        top = tk.Frame(self, bg=palette.bg)
        top.pack(fill="x", padx=px(14), pady=(px(14), px(6)))
        heading = tk.Frame(top, bg=palette.bg)
        heading.pack(side="left")
        tk.Label(heading, text="Today", font=fonts.heading, bg=palette.bg, fg=palette.text).pack(
            anchor="w"
        )
        self._level_label = tk.Label(heading, font=fonts.small, bg=palette.bg, fg=palette.muted)
        self._level_label.pack(anchor="w")
        self._bar = ProgressBar(heading, theme, bg=palette.bg, width=150, height=5)
        self._bar.pack(anchor="w", pady=(px(3), 0))
        Chip(
            top, theme, "Full view", bg=palette.bg, fill=palette.primary, fg=palette.on_primary,
            hover_fill=palette.primary_hover, font=fonts.small_bold,
            command=self.app.close_mini, padx=12, pady=6, radius=10,
        ).pack(side="right", anchor="n")  # fmt: skip

        controls = tk.Frame(self, bg=palette.bg)
        controls.pack(fill="x", padx=px(14))
        self._top_chip = Chip(
            controls, theme, "", bg=palette.bg, fill=palette.bg, fg=palette.muted,
            font=fonts.small_bold, command=self._toggle_on_top, padx=10, pady=4,
        )  # fmt: skip
        self._top_chip.pack(side="left")
        self._corner_chip = Chip(
            controls, theme, "", bg=palette.bg, fill=palette.bg, fg=palette.muted,
            outline=palette.border, hover_fill=palette.surface, font=fonts.small_bold,
            command=self._cycle_corner, padx=10, pady=4,
        )  # fmt: skip
        self._corner_chip.pack(side="left", padx=(px(6), 0))
        self._paint_controls()

        self._quick_add = Field(self, theme, "Quick add a daily task", bg=palette.bg)
        self._quick_add.pack(side="bottom", fill="x", padx=px(14), pady=(px(4), px(14)))
        self._quick_add.on_return(self._add)
        self._status = tk.Label(
            self, text="", font=fonts.small, bg=palette.bg, fg=palette.muted, anchor="w"
        )
        self._status.pack(side="bottom", fill="x", padx=px(16))
        card = Panel(
            self, theme, bg=palette.bg, fill=palette.surface, outline=palette.border,
            radius=16, padx=10, pady=8, shadow=True,
        )  # fmt: skip
        card.pack(fill="both", expand=True, padx=px(14), pady=(px(10), px(4)))
        self.listing = ScrollList(card.inner, palette.surface)
        self.listing.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the current data."""
        theme = self._theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        character = self._book.progress.character()
        streak = self._book.progress.records().current_streak
        self._level_label.configure(
            text=f"Level {character.level} {character_title(character.level)}"
            + (f"  ·  ▲ {streak}-day streak" if streak else "")
        )
        self._bar.set(character.fraction)
        self.listing.clear()
        journal = self._book.journal.state()
        line = (
            f"Journal: {journal.bullets} bullets · {journal.tier.label}"
            if journal.tier else "Journal: nothing written yet today"
        )  # fmt: skip
        tk.Label(
            self.listing.inner, text=line, font=fonts.small_bold, bg=palette.surface,
            fg=rarity_colour(journal.tier, palette) if journal.tier else palette.faint, anchor="w",
        ).pack(fill="x", padx=px(6), pady=(px(6), px(4)))  # fmt: skip
        today = self._book.today()
        duties = [
            duty.state
            for duty in self._book.tasks.weekly_duties()
            if duty.day == today and not duty.done
        ]
        daily = [state for state in self._book.tasks.daily() if not state.done_today]
        for heading, states in (("DUTIES TODAY", duties), ("DAILY", daily)):
            if not states:
                continue
            tk.Label(
                self.listing.inner, text=heading, font=fonts.tiny_bold, bg=palette.surface,
                fg=palette.faint, anchor="w",
            ).pack(fill="x", padx=px(6), pady=(px(8), px(2)))  # fmt: skip
            for state in states:
                MiniRow(self, state)
        if not duties and not daily:
            tk.Label(
                self.listing.inner, text="Everything's done for today.", font=fonts.small,
                bg=palette.surface, fg=palette.faint,
            ).pack(pady=px(20))  # fmt: skip

    def say(self, message: str, *, error: bool = False) -> None:
        """Show a short message under the list."""
        palette = self._theme.palette
        self._status.configure(text=message, fg=palette.red if error else palette.muted)
        if self._status_job is not None:
            self.after_cancel(self._status_job)
        self._status_job = self.after(6000, lambda: self._status.configure(text=""))

    def _add(self) -> None:
        text = self._quick_add.value()
        skills = suggest_skills(text) or (Skill.WISDOM,)
        if self.app.call(self._book.tasks.add, text, Rarity.COMMON, skills) is not None:
            self._quick_add.entry.delete(0, "end")

    def _paint_controls(self) -> None:
        palette = self._theme.palette
        if self._on_top:
            self._top_chip.update_style(
                text="✓  Pinned on top", fill=palette.primary_soft, fg=palette.primary,
                outline=None, hover_fill=mix(palette.primary_soft, palette.primary, 0.12),
            )  # fmt: skip
        else:
            self._top_chip.update_style(
                text="Pin on top", fill=palette.bg, fg=palette.muted,
                outline=palette.border, hover_fill=palette.surface,
            )  # fmt: skip
        self._corner_chip.update_style(text=f"Position: {self._corner.label}")

    def _toggle_on_top(self) -> None:
        self._on_top = not self._on_top
        self.attributes("-topmost", self._on_top)
        self.app.call(self._book.set_setting, "mini.on_top", self._on_top)
        self._paint_controls()

    def _cycle_corner(self) -> None:
        self._corner = self._corner.next()
        self.app.call(self._book.set_setting, "mini.corner", self._corner.value)
        self._paint_controls()
        self._place_in_corner()

    def _place_in_corner(self) -> None:
        if self._corner is Corner.FREE:
            return
        self.update_idletasks()
        left, top, right, bottom = screen_work_area(self)
        border = max(self.winfo_rootx() - self.winfo_x(), 0)
        title_bar = max(self.winfo_rooty() - self.winfo_y(), 0)
        outer_width = self.winfo_width() + 2 * border
        outer_height = self.winfo_height() + title_bar + border
        x = left + self._margin
        y = top + self._margin
        if self._corner in (Corner.TOP_RIGHT, Corner.BOTTOM_RIGHT):
            x = right - outer_width - self._margin
        if self._corner in (Corner.BOTTOM_LEFT, Corner.BOTTOM_RIGHT):
            y = bottom - outer_height - self._margin
        self.geometry(f"+{max(x, left)}+{max(y, top)}")
