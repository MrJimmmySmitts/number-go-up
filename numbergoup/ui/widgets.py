"""UI widgets: chips, panels, fields, progress bars, lists and the date picker."""

from __future__ import annotations

import contextlib
import functools
import tkinter as tk
from collections.abc import Callable
from datetime import date, timedelta
from tkinter import font as tkfont
from typing import Any

from numbergoup.domain import MAX_TITLE_LENGTH
from numbergoup.ui.theme import Theme, contains, mix, recolour, round_rect, screen_work_area, tint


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


class DatePicker(tk.Toplevel):
    """A pop-up month calendar. Closes on a pick, Escape or a click outside."""

    def __init__(
        self,
        anchor: tk.Misc,
        theme: Theme,
        *,
        selected: date | None,
        today: date,
        on_pick: Callable[[date | None], None],
        allow_clear: bool = True,
        title: str = "",
        highlights: dict[date, str] | None = None,
    ) -> None:
        """Open the calendar just below ``anchor``.

        Args:
            on_pick: Called with the chosen date, or ``None`` if cleared.
            allow_clear: Offer a "No date" button.
            title: Optional caption above the month.
            highlights: Dates to shade, mapped to their colour (days with journal bullets).
        """
        super().__init__(anchor.winfo_toplevel())
        self._theme = theme
        self._palette = palette = theme.palette
        self._fonts = theme.fonts
        self._selected = selected
        self._today = today
        self._on_pick = on_pick
        self._highlights = highlights or {}
        self._month = (selected or today).replace(day=1)
        self._hover: date | None = None
        self._cell = theme.px(34)
        self._closed = False

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=palette.border)
        body = tk.Frame(self, bg=palette.surface)
        body.pack(padx=1, pady=1)
        pad = theme.px(12)

        if title:
            tk.Label(
                body, text=title, font=self._fonts.small_bold, bg=palette.surface, fg=palette.muted
            ).pack(anchor="w", padx=pad, pady=(pad, 0))
        header = tk.Frame(body, bg=palette.surface)
        header.pack(fill="x", padx=pad, pady=(theme.px(8), theme.px(4)))
        self._chip(header, "‹", lambda: self._shift(-1)).pack(side="left")
        self._chip(header, "›", lambda: self._shift(1)).pack(side="right")
        self._month_label = tk.Label(
            header, font=self._fonts.body_bold, bg=palette.surface, fg=palette.text
        )
        self._month_label.pack(side="left", expand=True)

        self._grid = tk.Canvas(
            body,
            width=self._cell * 7,
            height=self._cell * 7,
            bg=palette.surface,
            highlightthickness=0,
            bd=0,
        )
        self._grid.pack(padx=pad)
        self._grid.bind("<Motion>", self._on_motion)
        self._grid.bind("<Leave>", lambda _event: self._set_hover(None))
        self._grid.bind("<ButtonRelease-1>", self._on_grid_release)

        footer = tk.Frame(body, bg=palette.surface)
        footer.pack(fill="x", padx=pad, pady=(theme.px(6), pad))
        quick = [
            ("Today", today),
            ("Tomorrow", today + timedelta(days=1)),
            ("Next week", today + timedelta(days=7)),
        ]
        for label, value in quick:
            self._chip(footer, label, functools.partial(self._pick, value), soft=True).pack(
                side="left", padx=(0, theme.px(4))
            )
        if allow_clear:
            self._chip(footer, "No date", lambda: self._pick(None)).pack(side="right")

        self.bind("<Escape>", lambda _event: self.close())
        self.bind("<FocusOut>", self._on_focus_out)
        self._ready = False
        self.bind("<Button-1>", self._on_any_click, add="+")
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", self._on_wheel)
        self.bind("<Button-5>", self._on_wheel)
        self._draw()
        self._place_below(anchor)
        self.after(20, self._take_focus)

    def close(self) -> None:
        """Close without choosing."""
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(tk.TclError):
            self.grab_release()
        self.destroy()

    def _chip(
        self, parent: tk.Misc, text: str, command: Callable[[], None], *, soft: bool = False
    ) -> Chip:
        palette = self._palette
        return Chip(
            parent,
            self._theme,
            text,
            bg=palette.surface,
            fill=palette.primary_soft if soft else palette.surface,
            fg=palette.primary if soft else palette.text,
            font=self._fonts.small_bold,
            hover_fill=mix(palette.primary_soft, palette.primary, 0.12) if soft else palette.hover,
            command=command,
            padx=9,
            pady=4,
        )

    def _take_focus(self) -> None:
        with contextlib.suppress(tk.TclError):
            self.focus_force()
            self.grab_set()
        self.after(200, self._mark_ready)

    def _mark_ready(self) -> None:
        self._ready = True

    def _on_focus_out(self, event: tk.Event[Any]) -> None:
        """Close when the user switches to another program."""
        if self._ready and event.widget is self:
            self.after(50, self._close_if_unfocused)

    def _close_if_unfocused(self) -> None:
        if self._closed:
            return
        try:
            focused = self.focus_get()
        except (KeyError, tk.TclError):
            focused = None
        if focused is None:
            self.close()

    def _place_below(self, anchor: tk.Misc) -> None:
        self.update_idletasks()
        left, top, right, bottom = screen_work_area(self)
        width, height = self.winfo_reqwidth(), self.winfo_reqheight()
        gap = self._theme.px(6)
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() + anchor.winfo_height() + gap
        if y + height > bottom:
            y = anchor.winfo_rooty() - height - gap
        x = max(left, min(x, right - width))
        y = max(top, y)
        self.geometry(f"+{x}+{y}")

    def _shift(self, months: int) -> None:
        index = self._month.year * 12 + self._month.month - 1 + months
        self._month = date(index // 12, index % 12 + 1, 1)
        self._draw()

    def _first_cell(self) -> date:
        return self._month - timedelta(days=self._month.weekday())

    def _date_at(self, x: int, y: int) -> date | None:
        column, row = x // self._cell, y // self._cell - 1
        if not (0 <= column < 7 and 0 <= row < 6):
            return None
        return self._first_cell() + timedelta(days=row * 7 + column)

    def _draw(self) -> None:
        palette = self._palette
        canvas = self._grid
        cell = self._cell
        canvas.delete("all")
        self._month_label.configure(text=f"{self._month:%B %Y}")
        for column, name in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
            canvas.create_text(
                column * cell + cell / 2,
                cell / 2,
                text=name,
                font=self._fonts.tiny_bold,
                fill=palette.faint,
            )
        first = self._first_cell()
        inset = self._theme.px(3)
        for index in range(42):
            day = first + timedelta(days=index)
            row, column = 1 + index // 7, index % 7
            x1, y1 = column * cell + inset, row * cell + inset
            x2, y2 = x1 + cell - 2 * inset, y1 + cell - 2 * inset
            in_month = day.month == self._month.month
            colour = palette.text if in_month else palette.faint
            font = self._fonts.small
            shade = self._highlights.get(day)
            if day == self._selected:
                round_rect(canvas, x1, y1, x2, y2, cell / 2, fill=palette.primary, outline="")
                colour, font = palette.on_primary, self._fonts.small_bold
            elif shade is not None:
                fill = mix(tint(shade, palette), shade, 0.25 if day != self._hover else 0.4)
                round_rect(canvas, x1, y1, x2, y2, cell / 2, fill=fill, outline=shade)
                colour, font = palette.text, self._fonts.small_bold
            elif day == self._hover:
                round_rect(canvas, x1, y1, x2, y2, cell / 2, fill=palette.hover, outline="")
            if day == self._today and day != self._selected:
                round_rect(
                    canvas, x1, y1, x2, y2, cell / 2,
                    fill="", outline=palette.primary, width=max(self._theme.px(1.5), 1),
                )  # fmt: skip
                colour, font = palette.primary, self._fonts.small_bold
            canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2, text=str(day.day), font=font, fill=colour
            )

    def _set_hover(self, day: date | None) -> None:
        if day != self._hover:
            self._hover = day
            self._draw()

    def _on_motion(self, event: tk.Event[Any]) -> None:
        self._set_hover(self._date_at(event.x, event.y))

    def _on_grid_release(self, event: tk.Event[Any]) -> None:
        day = self._date_at(event.x, event.y)
        if day is not None:
            self._pick(day)

    def _on_any_click(self, event: tk.Event[Any]) -> None:
        if not self._closed and not contains(self, event.x_root, event.y_root):
            self.close()

    def _on_wheel(self, event: tk.Event[Any]) -> str:
        upward = event.num == 4 or getattr(event, "delta", 0) > 0
        self._shift(-1 if upward else 1)
        return "break"

    def _pick(self, day: date | None) -> None:
        self.close()
        self._on_pick(day)
