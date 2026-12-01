"""The round completion marker on a task: empty, filling or done."""

from __future__ import annotations

import tkinter as tk

from numbergoup.palette import mix, tint
from numbergoup.ui.theme import Theme


class HoldOrb(tk.Canvas):
    """The round completion marker on a task: empty, filling (anticlockwise) or done."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        colour: str | None = None,
        done: bool = False,
        size: float = 24,
    ) -> None:
        """Create the orb; ``colour`` (the task's rarity) tints the filling ring."""
        self._palette = theme.palette
        self._colour = colour or theme.palette.primary
        self._size = theme.px(size)
        self._stroke = max(theme.px(2.4), 2)
        super().__init__(
            parent, bg=bg, width=self._size, height=self._size, highlightthickness=0, bd=0
        )
        self.done = done
        self._progress = 0.0
        self._hovering = False
        self._draw()

    def set_hover(self, hovering: bool) -> None:
        """Hint that the task can be held."""
        self._hovering = hovering
        self._draw()

    def set_progress(self, progress: float) -> None:
        """Fill the ring to ``progress`` (0 to 1), anticlockwise from the top."""
        self._progress = max(0.0, min(progress, 1.0))
        self._draw()

    def set_done(self) -> None:
        """Show the finished tick."""
        self.done = True
        self._progress = 0.0
        self._draw()

    def reset(self) -> None:
        """Empty the ring after a cancelled hold."""
        self._progress = 0.0
        self._draw()

    def _draw(self) -> None:
        palette = self._palette
        size, stroke = self._size, self._stroke
        inset = stroke / 2 + 1
        box = (inset, inset, size - inset, size - inset)
        tick = (size * 0.3, size * 0.52, size * 0.44, size * 0.66, size * 0.71, size * 0.36)
        self.delete("all")
        if self.done:
            self.create_oval(*box, fill=palette.green, outline=palette.green, width=stroke)
            self.create_line(
                list(tick), fill="#FFFFFF", width=stroke, capstyle="round", joinstyle="round"
            )
            return
        if self._progress > 0:
            self.create_oval(
                *box, fill=tint(self._colour, palette), outline=palette.border, width=stroke
            )
            self.create_arc(
                *box, start=90, extent=359.9 * self._progress, style="arc",
                outline=self._colour, width=stroke + 1,
            )  # fmt: skip
            return
        ring = self._colour if self._hovering else mix(palette.faint, self._colour, 0.35)
        self.create_oval(*box, fill="", outline=ring, width=stroke)
