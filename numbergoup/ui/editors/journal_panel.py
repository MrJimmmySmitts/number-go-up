"""The bullet journal panel: a day's bullets, the date and its tier."""

from __future__ import annotations

import contextlib
import tkinter as tk
from datetime import date, timedelta
from typing import Any, TYPE_CHECKING

from numbergoup.domain.text import long_date
from numbergoup.ui.theme import mix, rarity_colour, tint
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.date_picker import DatePicker
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.scroll_list import ScrollList
from numbergoup.ui.editors.bullet_editor import BulletEditor, BulletRow

if TYPE_CHECKING:
    from numbergoup.ui.host import EditorHost


class JournalPanel(BulletEditor):
    """The journal: a date's bullets, saved as you type, scored as an automatic task."""

    def __init__(self, app: EditorHost, card: tk.Frame, day: date) -> None:
        """Build the panel inside ``card`` showing ``day``."""
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        top = tk.Frame(card, bg=surface)
        top.pack(fill="x", pady=(0, px(8)))
        tk.Label(top, text="Bullet journal", font=fonts.heading, bg=surface, fg=palette.text).pack(
            side="left"
        )
        self._count = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._count.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        self.tier_chip = Chip(
            top, theme, "", bg=surface, fill=palette.track, fg=palette.faint,
            font=fonts.tiny_bold, padx=8, pady=3,
        )  # fmt: skip
        self.tier_chip.pack(side="right")
        self._next_tier = tk.Label(top, font=fonts.small, bg=surface, fg=palette.muted)
        self._next_tier.pack(side="right", padx=(0, px(8)))

        nav = Panel(
            card, theme, bg=surface, fill=palette.field, outline=palette.border,
            radius=12, padx=4, pady=3, fit="y",
        )  # fmt: skip
        nav.pack(fill="x")
        arrows: dict[str, Any] = {
            "bg": palette.field, "fill": palette.field, "fg": palette.muted,
            "hover_fill": palette.hover, "font": fonts.date, "padx": 12, "pady": 2, "radius": 8,
        }  # fmt: skip
        Chip(nav.inner, theme, "‹", command=lambda: self.go(-1), **arrows).pack(side="left")
        Chip(nav.inner, theme, "›", command=lambda: self.go(1), **arrows).pack(side="right")
        self._today_chip = Chip(
            nav.inner, theme, "Today", bg=palette.field, fill=palette.primary_soft,
            fg=palette.primary, font=fonts.small_bold, command=self.go_today,
            padx=10, pady=4, radius=8,
        )  # fmt: skip
        self._today_chip.pack(side="right", padx=(0, px(4)))
        self._date_chip = Chip(
            nav.inner, theme, "", bg=palette.field, fill=palette.field, fg=palette.text,
            hover_fill=palette.hover, font=fonts.date, command=self._pick_day,
            padx=12, pady=2, radius=8,
        )  # fmt: skip
        self._date_chip.pack(side="left", expand=True)

        tk.Label(
            card,
            text="Enter adds a bullet  ·  Click the date for the calendar  ·  Right-click for more",
            font=fonts.small,
            bg=surface,
            fg=palette.faint,
        ).pack(side="bottom", fill="x", pady=(px(6), 0))
        listing = ScrollList(card, surface)
        listing.pack(fill="both", expand=True, pady=(px(8), 0))
        super().__init__(app, listing, surface)
        self.day = day
        self.render()

    # ----- showing a day -----

    def render(self) -> None:
        """Show the current day's bullets."""
        entries = self.book.journal.entries_on(self.day)
        self.fill(
            ((entry.id, entry.text) for entry in entries),
            "Add a bullet…" if entries else "Start writing…",
        )
        palette = self.theme.palette
        self._date_chip.update_style(text=long_date(self.day))
        on_today = self.day == self.book.today()
        self._today_chip.update_style(
            fill=palette.track if on_today else palette.primary_soft,
            fg=palette.faint if on_today else palette.primary,
            hover_fill=None if on_today else mix(palette.primary_soft, palette.primary, 0.12),
        )
        self.update_count()

    def update_count(self) -> None:
        """Refresh the bullet count and the day's tier."""
        saved = sum(1 for row in self.rows if row.entry_id is not None)
        self._count.configure(text=f"{saved} bullet{'' if saved == 1 else 's'}")
        palette = self.theme.palette
        state = self.book.journal.state(self.day)
        if state.tier is None:
            self.tier_chip.update_style(
                text="Write to log the journal", fill=palette.track, fg=palette.faint
            )
        else:
            colour = rarity_colour(state.tier, palette)
            self.tier_chip.update_style(
                text=f"◆ {state.tier.label.upper()}  ·  WIS +{state.reward}",
                fill=tint(colour, palette),
                fg=colour,
            )
        upcoming = state.next_tier
        if upcoming is None:
            self._next_tier.configure(text="Top tier!")
        else:
            needed, rarity = upcoming
            more = needed - state.bullets
            self._next_tier.configure(
                text=f"{more} more for {rarity.label}",
                fg=rarity_colour(rarity, palette),
            )

    def show_day(self, day: date) -> None:
        """Save any edits, then switch to ``day``."""
        self.flush()
        self.day = day
        self.render()

    def go(self, days: int) -> None:
        """Move forward or back by ``days``."""
        self.show_day(self.day + timedelta(days=days))

    def go_today(self) -> None:
        """Show today."""
        self.show_day(self.book.today())

    def _highlights(self) -> dict[date, str]:
        palette = self.theme.palette
        return {
            day: rarity_colour(tier, palette) for day, tier in self.book.journal.tiers().items()
        }

    def _pick_day(self) -> None:
        def jump(day: date | None) -> None:
            if day is not None:
                self.show_day(day)

        DatePicker(
            self._date_chip,
            self.theme,
            selected=self.day,
            today=self.book.today(),
            on_pick=jump,
            allow_clear=False,
            title="SHADED DAYS HAVE ENTRIES",
            highlights=self._highlights(),
        )

    # ----- saving -----

    def edited(self, row: BulletRow) -> None:
        """Save a moment after typing stops."""
        if row.save_job is not None:
            row.text.after_cancel(row.save_job)
        row.save_job = row.text.after(700, lambda: self.commit(row))

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Write a row to the database, removing it if it was left empty."""
        if row.save_job is not None:
            with contextlib.suppress(tk.TclError):
                row.text.after_cancel(row.save_job)
            row.save_job = None
        if not row.alive or row not in self.rows:
            return
        text = " ".join(row.value().split())
        if not text:
            if finishing:
                self.discard(row)
                self.remove(row)
                self.update_count()
            return
        if row.entry_id is None:
            entry = self.app.call(
                self.book.journal.add, self.day, text, self._previous_saved_id(row)
            )
            if entry is not None:
                row.entry_id = entry.id
                row.saved_text = text
                self.update_count()
        elif text != row.saved_text:
            if self.app.call(self.book.journal.update, row.entry_id, text) is not None:
                row.saved_text = text

    def discard(self, row: BulletRow) -> None:
        """Delete a removed bullet from the database."""
        if row.entry_id is not None:
            self.app.call(self.book.journal.delete, row.entry_id)
            row.entry_id = None
        self.update_count()

    def flush(self) -> None:
        """Save every row now, dropping empty ones."""
        for row in list(self.rows):
            self.commit(row, finishing=True)

    def _previous_saved_id(self, row: BulletRow) -> int | None:
        for earlier in reversed(self.rows[: self.rows.index(row)]):
            if earlier.entry_id is not None:
                return earlier.entry_id
        return None

    # ----- menu -----

    def row_menu(self, event: tk.Event[Any], row: BulletRow) -> None:
        """Offer turning a bullet into a task, moving it, or deleting it."""
        self.commit(row)
        menu = self.app.menu()
        if row.entry_id is not None:
            entry_id = row.entry_id
            menu.add_command(
                label="Add to the task catalogue",
                command=lambda: self._copy_to_tasks(entry_id),
            )
            menu.add_command(label="Move to another day…", command=lambda: self._move(row))
            menu.add_separator()
        menu.add_command(label="Delete bullet", command=lambda: self._delete(row))
        self.app.popup(menu, event.x_root, event.y_root)

    def _copy_to_tasks(self, entry_id: int) -> None:
        task = self.app.call(self.book.tasks.copy_from_journal, entry_id)
        if task is not None:
            self.app.say(f"Added “{task.title}” to {task.category.label} and Daily tasks.")

    def _move(self, row: BulletRow) -> None:
        def move(day: date | None) -> None:
            if day is None or row.entry_id is None:
                return
            if self.app.call(self.book.journal.move, row.entry_id, day) is not None:
                self.remove(row)
                self.update_count()
                self.app.say(f"Moved to {long_date(day)}.")

        DatePicker(
            row.frame,
            self.theme,
            selected=None,
            today=self.book.today(),
            on_pick=move,
            allow_clear=False,
            title="MOVE TO",
            highlights=self._highlights(),
        )

    def _delete(self, row: BulletRow) -> None:
        self.discard(row)
        self.remove(row)
        self.update_count()
