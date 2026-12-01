"""A rounded text box with hint text, optionally masked for passwords."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import font as tkfont
from typing import Any

from numbergoup.domain.constants import MAX_TITLE_LENGTH
from numbergoup.ui.theme import Theme
from numbergoup.ui.widgets.panel import Panel


class Field(Panel):
    """A rounded text box that shows grey hint text while empty."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        placeholder: str,
        *,
        bg: str,
        width: int = 20,
        fill: str | None = None,
        outline: str | None = None,
        font: tkfont.Font | None = None,
        max_length: int = MAX_TITLE_LENGTH,
        secret: bool = False,
    ) -> None:
        """Create the box with ``placeholder`` as its hint; typing stops at ``max_length``.

        A ``secret`` box (for passwords) shows dots instead of what's typed.
        """
        palette = theme.palette
        fill = fill or palette.field
        super().__init__(
            parent, theme, bg=bg, fill=fill, outline=outline or palette.border,
            radius=10, padx=12, pady=8, fit="y",
        )  # fmt: skip
        self._palette = palette
        self._placeholder = placeholder
        self._showing = False
        self._secret = secret
        self.rest_outline = outline or palette.border
        self.entry = tk.Entry(
            self.inner,
            font=font or theme.fonts.body,
            width=width,
            relief="flat",
            bd=0,
            highlightthickness=0,
            bg=fill,
            insertbackground=palette.text,
            validate="key",
            validatecommand=(
                parent.register(lambda proposed: len(proposed) <= max_length),
                "%P",
            ),
        )
        self.entry.pack(fill="x")
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Button-1>", lambda _event: self.entry.focus_set())
        self._show_placeholder()

    def value(self) -> str:
        """Return what the user typed, without the hint."""
        return "" if self._showing else self.entry.get()

    def clear(self) -> None:
        """Empty the box, showing the hint again if it doesn't have focus."""
        self.entry.delete(0, "end")
        if self.entry.focus_get() is not self.entry:
            self._show_placeholder()

    def set_value(self, text: str) -> None:
        """Replace the contents with real text (not the hint)."""
        self._showing = False
        self.entry.configure(fg=self._palette.text, show=self._mask)
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def set_placeholder(self, text: str) -> None:
        """Change the hint text."""
        self._placeholder = text
        if self._showing:
            self.entry.delete(0, "end")
            self.entry.insert(0, text)

    def on_return(self, callback: Callable[[], None]) -> None:
        """Call ``callback`` when Enter is pressed in the box."""
        self.entry.bind("<Return>", lambda _event: callback())

    def focus_set(self) -> None:
        """Put the cursor in the box."""
        self.entry.focus_set()

    def _show_placeholder(self) -> None:
        if not self.entry.get():
            self._showing = True
            self.entry.insert(0, self._placeholder)
            self.entry.configure(fg=self._palette.faint, show="")

    def _on_focus_in(self, _event: tk.Event[Any]) -> None:
        self.set_outline(self._palette.primary)
        if self._showing:
            self.entry.delete(0, "end")
            self._showing = False
            self.entry.configure(fg=self._palette.text, show=self._mask)

    @property
    def _mask(self) -> str:
        return "•" if self._secret else ""

    def _on_focus_out(self, _event: tk.Event[Any]) -> None:
        self.set_outline(self.rest_outline)
        self._show_placeholder()
