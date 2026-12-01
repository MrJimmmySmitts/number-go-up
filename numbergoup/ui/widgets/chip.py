"""A rounded label or button that looks the same on every platform."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import font as tkfont
from typing import Any

from numbergoup.ui.theme import Theme, contains, round_rect


class Chip(tk.Canvas):
    """A rounded label or button, drawn so it looks the same on every platform."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        text: str,
        *,
        bg: str,
        fill: str,
        fg: str,
        font: tkfont.Font | None = None,
        hover_fill: str | None = None,
        outline: str | None = None,
        dot: str | None = None,
        command: Callable[[], None] | None = None,
        padx: float = 12,
        pady: float = 5,
        radius: float | None = None,
    ) -> None:
        """Create the chip; ``radius=None`` makes a full pill shape."""
        super().__init__(
            parent, bg=bg, highlightthickness=0, bd=0, cursor="hand2" if command else ""
        )
        self._theme = theme
        self._text = text
        self._fill = fill
        self._fg = fg
        self._font = font or theme.fonts.body
        self._hover_fill = hover_fill
        self._outline = outline
        self._dot = dot
        self._command = command
        self._padx = theme.px(padx)
        self._pady = theme.px(pady)
        self._radius = None if radius is None else theme.px(radius)
        self._hovering = False
        self._draw()
        if command is not None:
            self.bind("<Enter>", lambda _event: self._set_hover(True))
            self.bind("<Leave>", lambda _event: self._set_hover(False))
            self.bind("<ButtonRelease-1>", self._on_release)

    def update_style(self, **changes: Any) -> None:
        """Change any of ``text``, ``fill``, ``fg``, ``hover_fill``, ``outline``, ``dot``."""
        for key, value in changes.items():
            setattr(self, f"_{key}", value)
        self._draw()

    def _set_hover(self, hovering: bool) -> None:
        self._hovering = hovering
        self._draw()

    def _on_release(self, event: tk.Event[Any]) -> None:
        if self._command is not None and contains(self, event.x_root, event.y_root):
            self._command()

    def _draw(self) -> None:
        text_width = self._font.measure(self._text)
        dot_width = self._theme.px(13) if self._dot else 0
        width = text_width + dot_width + 2 * self._padx
        height = self._font.metrics("linespace") + 2 * self._pady
        self.configure(width=width, height=height)
        self.delete("all")
        fill = self._hover_fill if self._hovering and self._hover_fill else self._fill
        radius = height / 2 if self._radius is None else self._radius
        round_rect(
            self, 0, 0, width - 1, height - 1, radius, fill=fill, outline=self._outline or fill
        )
        x = (width - text_width - dot_width) / 2
        if self._dot:
            size = self._theme.px(3.5)
            self.create_oval(
                x, height / 2 - size, x + 2 * size, height / 2 + size, fill=self._dot, outline=""
            )
            x += dot_width
        self.create_text(x, height / 2, text=self._text, font=self._font, fill=self._fg, anchor="w")
