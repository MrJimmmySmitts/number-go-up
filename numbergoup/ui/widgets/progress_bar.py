"""A thin rounded progress bar that can glide to a new value."""

from __future__ import annotations

import contextlib
import tkinter as tk

from numbergoup.ui.theme import Theme, round_rect


class ProgressBar(tk.Canvas):
    """A thin rounded bar showing progress, which can glide to a new value."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        width: float = 150,
        height: float = 6,
        colour: str | None = None,
    ) -> None:
        """Create an empty bar; ``colour`` defaults to the primary blue."""
        self._theme = theme
        self._width = theme.px(width)
        self._height = max(theme.px(height), 3)
        self._colour = colour or theme.palette.primary
        self._fraction = 0.0
        self._job: str | None = None
        super().__init__(
            parent, bg=bg, width=self._width, height=self._height, highlightthickness=0, bd=0
        )
        self._draw(0.0)

    def set(self, fraction: float) -> None:
        """Jump straight to ``fraction`` (0 to 1)."""
        self._cancel()
        self._fraction = fraction
        self._draw(fraction)

    def animate_to(self, fraction: float, *, wrapped: bool = False, duration: int = 500) -> None:
        """Glide to ``fraction``; ``wrapped`` fills to the end first (a level-up)."""
        self._cancel()
        legs = [(self._fraction, 1.0), (0.0, fraction)] if wrapped else [(self._fraction, fraction)]
        frames = max(duration // 16 // len(legs), 1)
        steps = [
            start + (end - start) * (1 - (1 - frame / frames) ** 3)
            for start, end in legs
            for frame in range(1, frames + 1)
        ]
        self._fraction = fraction
        self._play(steps)

    def _play(self, steps: list[float]) -> None:
        if not steps:
            self._job = None
            return
        self._draw(steps[0])
        self._job = self.after(16, lambda: self._play(steps[1:]))

    def _cancel(self) -> None:
        if self._job is not None:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._job)
            self._job = None

    def _draw(self, fraction: float) -> None:
        palette = self._theme.palette
        self.delete("all")
        width, height = self._width, self._height
        round_rect(self, 0, 0, width - 1, height - 1, height / 2, fill=palette.border, outline="")
        if fraction > 0:
            filled = max(height, (width - 1) * min(fraction, 1.0))
            round_rect(self, 0, 0, filled, height - 1, height / 2, fill=self._colour, outline="")
