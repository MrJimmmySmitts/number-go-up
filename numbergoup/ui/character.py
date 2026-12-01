"""UI character: level badge and character strip."""

from __future__ import annotations

import functools
import tkinter as tk
from tkinter import simpledialog
from typing import TYPE_CHECKING

from numbergoup.domain.progress import character_title
from numbergoup.domain.skills import Skill
from numbergoup.palette import mix, skill_colour, tint
from numbergoup.ui.theme import Theme, on_hover
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.progress_bar import ProgressBar

if TYPE_CHECKING:
    from numbergoup.ui.host import CharacterHost


class LevelBadge(tk.Canvas):
    """A round badge showing the character's level."""

    def __init__(self, parent: tk.Misc, theme: Theme, *, bg: str, size: float = 54) -> None:
        """Create the badge at level 1."""
        self._theme = theme
        self._size = theme.px(size)
        super().__init__(
            parent, bg=bg, width=self._size, height=self._size, highlightthickness=0, bd=0
        )
        self.set(1)

    def set(self, level: int) -> None:
        """Show ``level``."""
        palette, fonts = self._theme.palette, self._theme.fonts
        size = self._size
        ring = max(self._theme.px(3), 2)
        self.delete("all")
        self.create_oval(1, 1, size - 1, size - 1, fill=palette.primary_soft, outline="")
        self.create_oval(
            ring + 1, ring + 1, size - ring - 1, size - ring - 1,
            fill=palette.primary, outline="",
        )  # fmt: skip
        self.create_text(
            size / 2,
            size * 0.3,
            text="LV",
            font=fonts.tiny_bold,
            fill=mix(palette.primary, "#FFFFFF", 0.7),
        )
        self.create_text(size / 2, size * 0.6, text=str(level), font=fonts.heading, fill="#FFFFFF")


class CharacterStrip:
    """The character sheet across the top: overall level, streak and the six skills."""

    def __init__(self, app: CharacterHost, parent: tk.Misc) -> None:
        """Build the sheet inside ``parent``."""
        self._app = app
        self._book = app.book
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        panel = Panel(
            parent, theme, bg=palette.bg, fill=surface, outline=palette.border,
            radius=18, padx=18, pady=12, shadow=True, fit="y",
        )  # fmt: skip
        panel.pack(fill="x", padx=px(24), pady=(0, px(14)))
        inner = panel.inner

        hero = tk.Frame(inner, bg=surface)
        hero.pack(side="left")
        self._badge = LevelBadge(hero, theme, bg=surface)
        self._badge.pack(side="left")
        info = tk.Frame(hero, bg=surface)
        info.pack(side="left", padx=(px(12), 0))
        name_row = tk.Frame(info, bg=surface)
        name_row.pack(anchor="w")
        self._name = tk.Label(
            name_row, font=fonts.heading, bg=surface, fg=palette.text, cursor="hand2"
        )
        self._name.pack(side="left")
        self._name.bind("<Button-1>", lambda _event: self._rename())
        self._streak = Chip(
            name_row, theme, "", bg=surface, fill=tint(palette.amber, palette), fg=palette.amber,
            font=fonts.tiny_bold, padx=7, pady=2,
        )  # fmt: skip
        self._streak.pack(side="left", padx=(px(8), 0))
        self._title = tk.Label(info, font=fonts.small, bg=surface, fg=palette.muted, anchor="w")
        self._title.pack(anchor="w")
        bar_row = tk.Frame(info, bg=surface)
        bar_row.pack(anchor="w", pady=(px(5), 0))
        self._bar = ProgressBar(bar_row, theme, bg=surface, width=160, height=7)
        self._bar.pack(side="left")
        self._xp = tk.Label(bar_row, font=fonts.tiny_bold, bg=surface, fg=palette.faint)
        self._xp.pack(side="left", padx=(px(8), 0))

        tk.Frame(inner, bg=palette.border, width=1).pack(side="left", fill="y", padx=px(18))

        grid = tk.Frame(inner, bg=surface)
        grid.pack(side="left", fill="x", expand=True)
        self._skills: dict[Skill, tuple[tk.Label, ProgressBar]] = {}
        for column, skill in enumerate(Skill):
            colour = skill_colour(skill, palette)
            grid.columnconfigure(column, weight=1, uniform="skill")
            cell = tk.Frame(grid, bg=surface)
            cell.grid(row=0, column=column, sticky="ew", padx=px(5))
            top = tk.Frame(cell, bg=surface)
            top.pack(fill="x")
            Chip(
                top, theme, skill.short, bg=surface, fill=tint(colour, palette), fg=colour,
                font=fonts.tiny_bold, padx=6, pady=2,
            ).pack(side="left")  # fmt: skip
            level = tk.Label(top, font=fonts.small_bold, bg=surface, fg=palette.text)
            level.pack(side="left", padx=(px(6), 0))
            tk.Label(
                cell, text=skill.label, font=fonts.small, bg=surface, fg=palette.muted, anchor="w"
            ).pack(fill="x", pady=(px(3), 0))
            bar = ProgressBar(cell, theme, bg=surface, width=80, height=5, colour=colour)
            bar.pack(anchor="w", pady=(px(3), 0))
            self._skills[skill] = (level, bar)
            on_hover(cell, functools.partial(self._explain, skill), lambda: None)

        self._levels: dict[Skill, int] = {}
        self._character_level: int | None = None
        self.update(animate=False)

    def update(self, *, animate: bool = True) -> None:
        """Show the latest levels and streak, gliding the bars if ``animate``."""
        progress = self._book.progress.skills()
        for skill, (label, bar) in self._skills.items():
            current = progress[skill]
            label.configure(text=f"Lv {current.level}")
            previous = self._levels.get(skill, current.level)
            if animate:
                bar.animate_to(current.fraction, wrapped=current.level > previous)
            else:
                bar.set(current.fraction)
            self._levels[skill] = current.level

        character = self._book.progress.character()
        streak = self._book.progress.records().current_streak
        self._badge.set(character.level)
        self._name.configure(text=self._book.setting("character.name", "Adventurer"))
        self._streak.update_style(
            text=f"▲ {streak}-day streak" if streak else "No streak yet",
            fg=self._app.palette.amber if streak else self._app.palette.faint,
            fill=tint(self._app.palette.amber, self._app.palette) if streak
            else self._app.palette.track,
        )  # fmt: skip
        self._title.configure(
            text=f"Level {character.level} {character_title(character.level)}"
            f"  ·  {character.total:,} XP earned"
        )
        self._xp.configure(text=f"{character.into} / {character.needed} XP")
        previous_level = self._character_level or character.level
        if animate:
            self._bar.animate_to(character.fraction, wrapped=character.level > previous_level)
        else:
            self._bar.set(character.fraction)
        self._character_level = character.level

    def _explain(self, skill: Skill) -> None:
        current = self._book.progress.skills()[skill]
        self._app.say(
            f"{skill.label} grows from {skill.blurb}.  "
            f"{current.needed - current.into} XP to level {current.level + 1}."
        )

    def _rename(self) -> None:
        name = simpledialog.askstring(
            "Character name",
            "What should your character be called?",
            initialvalue=self._book.setting("character.name", "Adventurer"),
            parent=self._app.root,
        )
        if name is not None and name.strip():
            self._app.call(self._book.set_setting, "character.name", " ".join(name.split()))
            self.update(animate=False)
