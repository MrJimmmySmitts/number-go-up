"""A row of cards that scrolls sideways."""

from __future__ import annotations

import time
import tkinter as tk
from typing import Any

from numbergoup.ui.theme import Theme


class Gallery(tk.Frame):
    """A row of cards that scrolls sideways: drag it, use the mouse wheel, or the arrows."""

    DRAG_THRESHOLD = 8

    def __init__(self, parent: tk.Misc, theme: Theme, *, bg: str) -> None:
        """Create an empty gallery."""
        super().__init__(parent, bg=bg)
        self._theme = theme
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, xscrollincrement=1)
        self._canvas.pack(fill="both", expand=True)
        self.inner = tk.Frame(self._canvas, bg=bg)
        self._window = self._canvas.create_window(0, 0, anchor="nw", window=self.inner)
        self._canvas.bind("<Configure>", self._on_resize)
        self.inner.bind("<Configure>", lambda _event: self._update_region())
        self._press_x: int | None = None
        self._press_left = 0.0
        self.dragging = False
        self._animation: str | None = None
        for widget in (self._canvas, self.inner):
            widget.bind("<ButtonPress-1>", self.press)
            widget.bind("<B1-Motion>", self.drag)
            widget.bind("<ButtonRelease-1>", lambda _event: self.release())

    @property
    def card_width(self) -> int:
        """Return the width each card should be."""
        return self._theme.px(176)

    def clear(self) -> None:
        """Remove every card."""
        for child in self.inner.winfo_children():
            child.destroy()

    @property
    def left(self) -> float:
        """Return how far the strip is scrolled, in pixels."""
        return float(self._canvas.canvasx(0))

    def _content_width(self) -> int:
        return max(self.inner.winfo_reqwidth(), 1)

    def _max_left(self) -> float:
        return max(self._content_width() - self._canvas.winfo_width(), 0)

    def set_left(self, pixels: float) -> None:
        """Scroll to ``pixels`` from the start."""
        clamped = max(0.0, min(pixels, self._max_left()))
        self._canvas.xview_moveto(clamped / self._content_width())

    def scroll_by(self, pixels: float) -> None:
        """Glide by ``pixels`` (negative goes back)."""
        if self._animation is not None:
            self.after_cancel(self._animation)
        start = self.left
        target = max(0.0, min(start + pixels, self._max_left()))
        began = time.monotonic()

        def step() -> None:
            progress = min((time.monotonic() - began) / 0.22, 1.0)
            self.set_left(start + (target - start) * (1 - (1 - progress) ** 3))
            self._animation = self.after(16, step) if progress < 1 else None

        step()

    def page(self, direction: int) -> None:
        """Glide about one view-width forward (``1``) or back (``-1``)."""
        self.scroll_by(direction * max(self._canvas.winfo_width() * 0.85, 120))

    def wheel(self, direction: int) -> None:
        """Scroll a little in response to the mouse wheel."""
        self.scroll_by(direction * self._theme.px(150))

    def press(self, event: tk.Event[Any]) -> None:
        """Remember where a possible drag started."""
        if self._animation is not None:
            self.after_cancel(self._animation)
            self._animation = None
        self._press_x = event.x_root
        self._press_left = self.left
        self.dragging = False

    def drag(self, event: tk.Event[Any]) -> bool:
        """Follow the pointer once it has moved far enough; return whether dragging."""
        if self._press_x is None:
            return False
        moved = event.x_root - self._press_x
        if not self.dragging and abs(moved) >= self.DRAG_THRESHOLD:
            self.dragging = True
        if self.dragging:
            self.set_left(self._press_left - moved)
        return self.dragging

    def release(self) -> bool:
        """End a press; return whether it was a drag."""
        was_dragging = self.dragging
        self._press_x = None
        self.dragging = False
        return was_dragging

    def _on_resize(self, event: tk.Event[Any]) -> None:
        self._canvas.itemconfigure(self._window, height=event.height)
        self._update_region()

    def _update_region(self) -> None:
        self._canvas.configure(scrollregion=(0, 0, self._content_width(), 1))
        self.set_left(self.left)
