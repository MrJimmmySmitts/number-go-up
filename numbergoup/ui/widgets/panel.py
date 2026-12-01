"""A rounded container with an optional soft shadow."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from numbergoup.ui.theme import Theme, recolour, round_rect


class Panel(tk.Canvas):
    """A rounded container with an optional soft shadow. Put children in :attr:`inner`."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        fill: str,
        outline: str | None = None,
        radius: float = 14,
        padx: float = 14,
        pady: float = 14,
        shadow: bool = False,
        fit: str = "",
        outline_width: float = 1,
    ) -> None:
        """Create the panel.

        Args:
            outline_width: Border thickness, before scaling.
            fit: ``"y"`` sizes the height to the contents, ``"xy"`` both sizes;
                otherwise the panel fills whatever space it is given.
        """
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=1, width=1)
        self._fill = fill
        self._outline = outline or fill
        self._radius = theme.px(radius)
        self._padx = theme.px(padx)
        self._pady = theme.px(pady)
        self._shadow = theme.px(3) if shadow else 0
        self._shadow_colour = theme.palette.shadow
        self._fit = fit
        self._outline_width = max(1, theme.px(outline_width))
        self.inner = tk.Frame(self, bg=fill)
        self._window = self.create_window(self._padx, self._pady, anchor="nw", window=self.inner)
        self.bind("<Configure>", self._redraw)
        if fit:
            self.inner.bind("<Configure>", self._fit_to_inner, add="+")
            self.after_idle(self._fit_to_inner)

    @property
    def fill(self) -> str:
        """Return the panel's background colour."""
        return self._fill

    def set_fill(self, colour: str) -> None:
        """Change the background colour, including children that shared it."""
        old = self._fill
        self._fill = colour
        if self._outline == old:
            self._outline = colour
        self.itemconfigure("body", fill=colour, outline=self._outline)
        recolour(self.inner, old, colour)

    def set_outline(self, colour: str) -> None:
        """Change the border colour."""
        self._outline = colour
        self.itemconfigure("body", outline=colour)

    def _fit_to_inner(self, _event: tk.Event[Any] | None = None) -> None:
        if not self.winfo_exists():
            return
        height = self.inner.winfo_reqheight() + 2 * self._pady + self._shadow
        if int(self.cget("height")) != height:
            self.configure(height=height)
        if "x" in self._fit:
            width = self.inner.winfo_reqwidth() + 2 * self._padx
            if int(self.cget("width")) != width:
                self.configure(width=width)

    def _redraw(self, event: tk.Event[Any]) -> None:
        width, height = event.width, event.height
        self.delete("shape")
        if self._shadow:
            round_rect(
                self, 1, self._shadow, width - 2, height - 1, self._radius,
                fill=self._shadow_colour, outline=self._shadow_colour, tags=("shape",),
            )  # fmt: skip
        inset = self._outline_width // 2
        round_rect(
            self, inset, inset, width - 1 - inset, height - 1 - self._shadow - inset,
            self._radius, fill=self._fill, outline=self._outline, width=self._outline_width,
            tags=("shape", "body"),
        )  # fmt: skip
        self.tag_lower("shape")
        if "x" not in self._fit:
            self.itemconfigure(self._window, width=max(width - 2 * self._padx, 1))
        if not self._fit:
            self.itemconfigure(self._window, height=max(height - 2 * self._pady - self._shadow, 1))
