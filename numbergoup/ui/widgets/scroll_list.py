"""A vertically scrolling column of rows."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any


class ScrollList(tk.Frame):
    """A vertically scrolling column of rows. Add rows to :attr:`inner`."""

    def __init__(self, parent: tk.Misc, bg: str) -> None:
        """Create an empty list."""
        super().__init__(parent, bg=bg)
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=16)
        self._bar = tk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self.inner = tk.Frame(self._canvas, bg=bg)
        self._window = self._canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._canvas.configure(yscrollcommand=self._bar.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        self._bar_shown = False
        self.inner.bind("<Configure>", self._on_inner_resize)
        self._canvas.bind("<Configure>", self._on_canvas_resize)

    def clear(self) -> None:
        """Remove every row."""
        for child in self.inner.winfo_children():
            child.destroy()

    def scroll(self, steps: int) -> None:
        """Scroll by ``steps`` notches of the mouse wheel, if there is overflow."""
        if self.inner.winfo_reqheight() > self._canvas.winfo_height():
            self._canvas.yview_scroll(steps * 3, "units")

    def see(self, widget: tk.Misc) -> None:
        """Scroll just enough to show ``widget`` (a row in :attr:`inner`)."""
        if not widget.winfo_exists():
            return
        self.update_idletasks()
        total = max(self.inner.winfo_height(), 1)
        view = self._canvas.winfo_height()
        top = widget.winfo_y()
        bottom = top + widget.winfo_height()
        first, last = (fraction * total for fraction in self._canvas.yview())
        if top < first:
            self._canvas.yview_moveto(top / total)
        elif bottom > last:
            self._canvas.yview_moveto(max(bottom - view, 0) / total)

    def scroll_to_top(self) -> None:
        """Jump back to the first row."""
        self._canvas.yview_moveto(0)

    def on_background_click(self, callback: Callable[[], None]) -> None:
        """Call ``callback`` when the empty space below the rows is clicked."""
        self._canvas.bind("<Button-1>", lambda _event: callback())

    def _on_inner_resize(self, _event: tk.Event[Any]) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        self._update_bar()

    def _on_canvas_resize(self, event: tk.Event[Any]) -> None:
        self._canvas.itemconfigure(self._window, width=event.width)
        self._update_bar()

    def _update_bar(self) -> None:
        """Show the scrollbar only when the rows don't fit."""
        needed = self.inner.winfo_reqheight() > self._canvas.winfo_height()
        if needed and not self._bar_shown:
            self._bar.pack(side="right", fill="y", padx=(4, 0), before=self._canvas)
        elif not needed and self._bar_shown:
            self._bar.pack_forget()
            self._canvas.yview_moveto(0)
        self._bar_shown = needed
