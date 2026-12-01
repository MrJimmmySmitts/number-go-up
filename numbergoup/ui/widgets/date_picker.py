"""A pop-up month calendar."""

from __future__ import annotations

import contextlib
import functools
import tkinter as tk
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from numbergoup.palette import mix, tint
from numbergoup.ui.theme import Theme, contains, round_rect, screen_work_area
from numbergoup.ui.widgets.chip import Chip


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
