"""Today's challenges: a few random tasks from the wider catalogue."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

from numbergoup.catalogue import CHALLENGE_COUNT
from numbergoup.ui.theme import mix
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.gallery.task_card import TaskCard

if TYPE_CHECKING:
    from numbergoup.ui.host import ChallengeHost


class ChallengeStrip:
    """A few random tasks from the wider catalogue, offered as today's challenges."""

    def __init__(self, app: ChallengeHost, card: tk.Frame) -> None:
        """Build the strip inside ``card``."""
        self.app = app
        self.book = app.book
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        top = tk.Frame(card, bg=surface)
        top.pack(fill="x")
        tk.Label(top, text="Challenges", font=fonts.heading, bg=surface, fg=palette.text).pack(
            side="left"
        )
        self._subtitle = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._subtitle.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        Chip(
            top, theme, "⟳ New set", bg=surface, fill=palette.primary_soft, fg=palette.primary,
            hover_fill=mix(palette.primary_soft, palette.primary, 0.12), font=fonts.small_bold,
            command=self._reroll, padx=10, pady=4, radius=10,
        ).pack(side="right")  # fmt: skip
        self._row = tk.Frame(card, bg=surface)
        self._row.pack(fill="both", expand=True, pady=(px(8), 0))
        for column in range(CHALLENGE_COUNT):
            self._row.columnconfigure(column, weight=1, uniform="challenge")
        self._row.rowconfigure(0, weight=1)
        self.refresh()

    def refresh(self) -> None:
        """Redraw today's challenges."""
        for child in self._row.winfo_children():
            child.destroy()
        picks = self.book.challenges.today()
        # Finished challenges leave the strip; Records lists them (with undo).
        states = [state for state in picks if not state.done_today]
        done = len(picks) - len(states)
        self._subtitle.configure(
            text=f"{done} of {len(picks)} done  ·  new picks at midnight"
            if done
            else "today's picks  ·  new ones at midnight"
        )
        gap = self.app.theme.px(4)
        for column, state in enumerate(states):
            card = TaskCard(self.app, self._row, state)
            card.tile.grid(row=0, column=column, sticky="nsew", padx=gap, pady=gap)
        if picks and not states:
            palette, fonts = self.app.palette, self.app.fonts
            tk.Label(
                self._row, text="Every challenge done today! New picks at midnight.",
                font=fonts.body, bg=palette.surface, fg=palette.faint,
            ).grid(row=0, column=0, columnspan=CHALLENGE_COUNT, sticky="nw", padx=gap, pady=(gap * 4, 0))  # fmt: skip

    def _reroll(self) -> None:
        self.app.call(self.book.challenges.reroll)
        self.app.say("A new set of challenges has been dealt.")
