"""The window for adding your own task to the catalogue."""

from __future__ import annotations

import functools
import tkinter as tk
from typing import Any, TYPE_CHECKING

from numbergoup.catalogue import guess_category
from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY, WEEKDAY_NAMES, describe_schedule
from numbergoup.domain.skills import Skill, suggest_skills
from numbergoup.ui.theme import rarity_colour, skill_colour, tint
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.field import Field

if TYPE_CHECKING:
    from numbergoup.ui.host import DialogHost


class NewTaskDialog(tk.Toplevel):
    """A small window for adding your own task to the catalogue."""

    def __init__(self, app: DialogHost, title: str, category: Category | None) -> None:
        """Open the dialog, pre-filled with ``title`` and ``category`` if given."""
        super().__init__(app.root)
        self._app = app
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.title("New task")
        self.configure(bg=palette.surface)
        self.resizable(False, False)
        self.transient(app.root)
        self._rarity = Rarity.COMMON
        self._category = category
        self._skills: set[Skill] = set()
        self._skills_touched = False
        self._weekdays = 0

        body = tk.Frame(self, bg=palette.surface)
        body.pack(padx=px(18), pady=px(16))
        tk.Label(
            body, text="NEW TASK", font=fonts.tiny_bold, bg=palette.surface, fg=palette.faint
        ).pack(anchor="w")
        self._input = Field(body, theme, "What's the task?", bg=palette.surface, width=42)
        self._input.pack(fill="x", pady=(px(6), 0))
        if title:
            self._input.set_value(title)
        self._input.on_return(self._add)
        self._input.entry.bind("<KeyRelease>", lambda _event: self._suggest(), add="+")
        self._input.entry.bind("<Escape>", lambda _event: self.destroy())

        row = tk.Frame(body, bg=palette.surface)
        row.pack(fill="x", pady=(px(10), 0))
        picker: dict[str, Any] = {
            "bg": palette.surface, "fill": palette.field, "fg": palette.text,
            "outline": palette.border, "hover_fill": palette.hover, "font": fonts.small_bold,
            "padx": 10, "pady": 6, "radius": 10,
        }  # fmt: skip
        self._category_chip = Chip(row, theme, "", command=self._choose_category, **picker)
        self._category_chip.pack(side="left", padx=(0, px(6)))
        self._rarity_chip = Chip(row, theme, "", command=self._choose_rarity, **picker)
        self._rarity_chip.pack(side="left")

        skills_row = tk.Frame(body, bg=palette.surface)
        skills_row.pack(fill="x", pady=(px(10), 0))
        tk.Label(
            skills_row, text="Trains", font=fonts.small, bg=palette.surface, fg=palette.muted
        ).pack(side="left", padx=(0, px(6)))
        self._toggles: dict[Skill, Chip] = {}
        for skill in Skill:
            chip = Chip(
                skills_row, theme, skill.short, bg=palette.surface, fill=palette.surface,
                fg=palette.faint, font=fonts.tiny_bold,
                command=functools.partial(self._toggle, skill), padx=6, pady=4,
            )  # fmt: skip
            chip.pack(side="left", padx=(0, px(3)))
            self._toggles[skill] = chip

        days_row = tk.Frame(body, bg=palette.surface)
        days_row.pack(fill="x", pady=(px(10), 0))
        tk.Label(
            days_row, text="Repeats", font=fonts.small, bg=palette.surface, fg=palette.muted
        ).pack(side="left", padx=(0, px(6)))
        self._day_chips: dict[int, Chip] = {}
        for index, name in enumerate(WEEKDAY_NAMES):
            chip = Chip(
                days_row, theme, name, bg=palette.surface, fill=palette.surface,
                fg=palette.faint, font=fonts.tiny_bold,
                command=functools.partial(self._toggle_day, 1 << index), padx=6, pady=4,
            )  # fmt: skip
            chip.pack(side="left", padx=(0, px(3)))
            self._day_chips[1 << index] = chip
        self._every_day_chip = Chip(
            days_row, theme, "Every day", bg=palette.surface, fill=palette.surface,
            fg=palette.faint, font=fonts.tiny_bold, command=self._toggle_every_day,
            padx=6, pady=4,
        )  # fmt: skip
        self._every_day_chip.pack(side="left", padx=(px(6), 0))
        self._schedule_note = tk.Label(
            body, font=fonts.small, bg=palette.surface, fg=palette.faint, anchor="w"
        )
        self._schedule_note.pack(fill="x", pady=(px(4), 0))

        buttons = tk.Frame(body, bg=palette.surface)
        buttons.pack(fill="x", pady=(px(14), 0))
        Chip(
            buttons, theme, "Add task", bg=palette.surface, fill=palette.primary,
            fg=palette.on_primary, hover_fill=palette.primary_hover, font=fonts.body_bold,
            command=self._add, padx=16, pady=6, radius=10,
        ).pack(side="right")  # fmt: skip
        Chip(
            buttons, theme, "Cancel", command=self.destroy, **picker
        ).pack(side="right", padx=(0, px(6)))  # fmt: skip
        self._suggest()
        self.update_idletasks()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.grab_set()
        self._input.focus_set()

    def _current_category(self) -> Category:
        return self._category or guess_category(self._input.value())

    def _suggest(self) -> None:
        if not self._skills_touched:
            self._skills = set(suggest_skills(self._input.value()))
        self._paint()

    def _paint(self) -> None:
        palette = self._app.palette
        colour = rarity_colour(self._rarity, palette)
        self._rarity_chip.update_style(text=f"{self._rarity.label}  ▾", dot=colour, fg=colour)
        self._category_chip.update_style(text=f"{self._current_category().label}  ▾")
        for skill, chip in self._toggles.items():
            tone = skill_colour(skill, palette)
            chosen = skill in self._skills
            chip.update_style(
                fill=tint(tone, palette) if chosen else palette.surface,
                fg=tone if chosen else palette.faint,
                outline=tone if chosen else palette.border,
                hover_fill=None if chosen else palette.hover,
            )
        chips = [*self._day_chips.items(), (EVERY_DAY, self._every_day_chip)]
        for bits, chip in chips:
            if bits == EVERY_DAY:
                chosen = self._weekdays == EVERY_DAY
            else:
                chosen = bool(self._weekdays & bits) and self._weekdays != EVERY_DAY
            chip.update_style(
                fill=palette.primary_soft if chosen else palette.surface,
                fg=palette.primary if chosen else palette.faint,
                outline=palette.primary if chosen else palette.border,
                hover_fill=None if chosen else palette.hover,
            )
        if self._weekdays == 0:
            note = "Not scheduled: it shows in Daily tasks."
        elif self._weekdays == EVERY_DAY:
            note = "Every day: always shown first in Daily tasks."
        else:
            note = f"Weekly duty on {describe_schedule(self._weekdays)}."
        self._schedule_note.configure(text=note)

    def _toggle_day(self, bit: int) -> None:
        if self._weekdays == EVERY_DAY:
            self._weekdays = 0
        self._weekdays ^= bit
        self._paint()

    def _toggle_every_day(self) -> None:
        self._weekdays = 0 if self._weekdays == EVERY_DAY else EVERY_DAY
        self._paint()

    def _toggle(self, skill: Skill) -> None:
        self._skills_touched = True
        self._skills ^= {skill}
        self._paint()

    def _choose_category(self) -> None:
        menu = self._app.menu()
        current = self._current_category()
        for category in Category:
            menu.add_command(
                label=("✓  " if category is current else "     ") + category.label,
                command=functools.partial(self._set_category, category),
            )
        self._app.popup_below(menu, self._category_chip)

    def _set_category(self, category: Category) -> None:
        self._category = category
        self._paint()

    def _choose_rarity(self) -> None:
        menu = self._app.menu()
        self._app.rarity_items(menu, self._rarity, self._set_rarity)
        self._app.popup_below(menu, self._rarity_chip)

    def _set_rarity(self, rarity: Rarity | None) -> None:
        if rarity is not None:
            self._rarity = rarity
            self._paint()

    def _add(self) -> None:
        task = self._app.call(
            self._app.book.tasks.add,
            self._input.value(),
            self._rarity,
            self._skills,
            self._current_category(),
            self._weekdays,
        )
        if task is not None:
            self._app.say(f"Added “{task.title}” to {task.category.label}.")
            self.destroy()
