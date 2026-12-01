"""A small horizontal slider for a whole number."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from numbergoup.palette import mix
from numbergoup.ui.theme import Theme


class Slider(tk.Canvas):
    """A small horizontal slider for a whole number. Drag or click it, scroll, or use arrows."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        value: int,
        maximum: int = 100,
        step: int = 5,
        width: float = 90,
        on_change: Callable[[int], None] | None = None,
        on_release: Callable[[int], None] | None = None,
    ) -> None:
        """Create the slider at ``value`` (0 to ``maximum``, in steps of ``step``).

        ``on_change`` runs while the value moves; ``on_release`` once it settles
        (mouse released, or after a scroll or key press).
        """
        self._theme = theme
        self._bg = bg
        self._maximum = maximum
        self._step = step
        self._value = self._clamp(value)
        self._muted = False
        self._focused = False
        self._on_change = on_change
        self._on_release = on_release
        self._knob = max(theme.px(7), 4)
        self._track = max(theme.px(4), 3)
        self._width = theme.px(width)
        height = 2 * self._knob + theme.px(6)
        super().__init__(
            parent, bg=bg, width=self._width, height=height,
            highlightthickness=0, bd=0, takefocus=1, cursor="hand2",
        )  # fmt: skip
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", lambda _event: self._settle())
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda _event: self._nudge(1))
        self.bind("<Button-5>", lambda _event: self._nudge(-1))
        self.bind("<Left>", lambda _event: self._nudge(-1))
        self.bind("<Down>", lambda _event: self._nudge(-1))
        self.bind("<Right>", lambda _event: self._nudge(1))
        self.bind("<Up>", lambda _event: self._nudge(1))
        self.bind("<FocusIn>", lambda _event: self._set_focus(True))
        self.bind("<FocusOut>", lambda _event: self._set_focus(False))
        self.bind("<Configure>", lambda _event: self._draw())
        self._draw()

    @property
    def value(self) -> int:
        """Return the current value."""
        return self._value

    def set(self, value: int) -> None:
        """Move to ``value`` without calling back."""
        self._value = self._clamp(value)
        self._draw()

    def set_muted(self, muted: bool) -> None:
        """Grey the slider out (it still works) to show its setting is switched off."""
        self._muted = muted
        self._draw()

    def _clamp(self, value: float) -> int:
        stepped = round(value / self._step) * self._step
        return int(min(max(stepped, 0), self._maximum))

    def _x_range(self) -> tuple[int, int]:
        return self._knob + 1, self._width - self._knob - 1

    def _value_at(self, x: int) -> int:
        left, right = self._x_range()
        fraction = (x - left) / max(right - left, 1)
        return self._clamp(fraction * self._maximum)

    def _change(self, value: int) -> None:
        if value != self._value:
            self._value = value
            self._draw()
            if self._on_change is not None:
                self._on_change(value)

    def _settle(self) -> None:
        if self._on_release is not None:
            self._on_release(self._value)

    def _on_press(self, event: tk.Event[Any]) -> str:
        self.focus_set()
        self._change(self._value_at(event.x))
        return "break"

    def _on_drag(self, event: tk.Event[Any]) -> str:
        self._change(self._value_at(event.x))
        return "break"

    def _on_wheel(self, event: tk.Event[Any]) -> str:
        self._nudge(1 if event.delta > 0 else -1)
        return "break"

    def _nudge(self, direction: int) -> str:
        before = self._value
        self._change(self._clamp(self._value + direction * self._step))
        if self._value != before:
            self._settle()
        return "break"

    def _set_focus(self, focused: bool) -> None:
        self._focused = focused
        self._draw()

    def _draw(self) -> None:
        palette = self._theme.palette
        self.delete("all")
        left, right = self._x_range()
        middle = int(self.cget("height")) // 2
        colour = palette.faint if self._muted else palette.primary
        knob_x = left + (right - left) * self._value / max(self._maximum, 1)
        self.create_line(
            left, middle, right, middle, fill=palette.border, width=self._track, capstyle="round"
        )
        if self._value > 0:
            self.create_line(
                left, middle, knob_x, middle, fill=colour, width=self._track, capstyle="round"
            )
        radius = self._knob
        ring = mix(colour, self._bg, 0.6) if self._focused else ""
        if ring:
            self.create_oval(
                knob_x - radius - 2, middle - radius - 2, knob_x + radius + 2, middle + radius + 2,
                fill=ring, outline="",
            )  # fmt: skip
        self.create_oval(
            knob_x - radius, middle - radius, knob_x + radius, middle + radius,
            fill=palette.surface, outline=colour, width=max(self._theme.px(2), 2),
        )  # fmt: skip
