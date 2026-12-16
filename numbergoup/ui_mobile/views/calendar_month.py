"""The Calendar tab's month: a grid of days with dots for what's on them, then the picked day.

A cell shows its date, and a dot for each event (up to three) and a smaller one
when it has notes; today is ringed and the picked day filled. Below the grid,
the picked day lists its events and notes, each tapped to change it, a field for
a new note, **+ Event**, and the duties due and tasks done that day.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import BODY_MEDIUM, CORNER_M, LABEL_SMALL, SPACE_S, roles
from numbergoup.domain.calendar import CalendarDay, day_label
from numbergoup.domain.day_notes import DayNote
from numbergoup.domain.events import Event
from numbergoup.ui_mobile.views.row_motion import Fresh

WEEKDAYS = ("M", "T", "W", "T", "F", "S", "S")
MOST_DOTS = 3
EVENT_DOT = "●"
NOTE_DOT = "•"
ALL_DAY = "All day"
NO_EVENTS = "Nothing on this day yet."
NOTE_HINT = "Add a note to this day"


def cell_dots(day: CalendarDay) -> str:
    """Return a cell's dots: one per event (three at most), and one for notes."""
    dots = EVENT_DOT * min(len(day.events), MOST_DOTS)
    return dots + (NOTE_DOT if day.notes else "")


def day_heading(day: date, today: date) -> str:
    """Return the picked day's heading, such as ``Today · Thursday 10 December``."""
    full = f"{day:%A} {day.day} {day:%B}"
    label = day_label(day, today)
    return f"{label}  ·  {full}" if label in ("Today", "Tomorrow") else full


def month_grid(
    days: list[CalendarDay],
    *,
    month: int,
    today: date,
    picked: date,
    colours: Palette,
    pick: Callable[[date], None],
) -> ft.Control:
    """Return the month's weeks as rows of seven cells; tapping one calls ``pick``."""
    header = ft.Row(
        [
            ft.Text(letter, size=11, color=colours.muted, expand=1, text_align=ft.TextAlign.CENTER)
            for letter in WEEKDAYS
        ]
    )
    weeks = [days[start : start + 7] for start in range(0, len(days), 7)]
    rows = [
        ft.Row(
            [
                _cell(d, month=month, today=today, picked=picked, colours=colours, pick=pick)
                for d in w
            ]
        )
        for w in weeks
    ]
    return ft.Column([header, *rows], spacing=4)


def _cell(
    day: CalendarDay,
    *,
    month: int,
    today: date,
    picked: date,
    colours: Palette,
    pick: Callable[[date], None],
) -> ft.Control:
    chosen = day.day == picked
    if chosen:
        colour = colours.on_primary
    elif day.day.month == month:
        colour = colours.text
    else:
        colour = colours.faint
    return ft.Container(
        content=ft.Column(
            [
                ft.Text(
                    str(day.day.day),
                    size=BODY_MEDIUM.size,
                    color=colour,
                    weight=ft.FontWeight.W_600,
                ),
                ft.Text(
                    cell_dots(day),
                    size=LABEL_SMALL.size,
                    color=colour if chosen else roles(colours).accent_text,
                ),
            ],
            spacing=0,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        expand=1,
        height=48,
        alignment=ft.Alignment.CENTER,
        border_radius=CORNER_M,
        bgcolor=colours.primary if chosen else None,
        border=ft.Border.all(1, colours.primary) if day.day == today and not chosen else None,
        on_click=lambda _e, d=day.day: pick(d),
        data=day.day,
    )


class DaySection:
    """The picked day below the grid: its events and notes, adding to it, and its routine."""

    def __init__(
        self,
        colours: Palette,
        *,
        open_event: Callable[[Event | None], None],
        open_note: Callable[[DayNote], None],
        add_note: Callable[[str], None],
        fresh: Fresh,
    ) -> None:
        """Build the section; :meth:`show` fills it with a day.

        ``fresh`` has an event or note saved arrive lit, and one deleted leave.
        """
        self.colours = colours
        self.fresh = fresh
        self.open_event = open_event
        self.open_note = open_note
        self.note_field: ft.TextField = ft.TextField(
            hint_text=NOTE_HINT, dense=True, prefix_icon=ft.Icons.ADD,
            capitalization=ft.TextCapitalization.SENTENCES,
        )  # fmt: skip
        self.note_field.on_submit = lambda _e: add_note(self.note_field.value or "")
        self.control = ft.Column(spacing=SPACE_S)

    def show(self, day: CalendarDay, today: date) -> None:
        """Show ``day``, named from ``today``."""
        colours = self.colours
        heading = ft.Row(
            [
                ft.Text(day_heading(day.day, today), weight=ft.FontWeight.W_700, expand=True),
                ft.FilledTonalButton(
                    "+ Event", on_click=lambda _e: self.open_event(None), height=34
                ),
            ]
        )
        rows: list[ft.Control] = [heading]
        rows += [self.fresh.row(("event", event.id), self._event(event)) for event in day.events]
        rows += [self.fresh.row(("note", note.id), self._note(note)) for note in day.notes]
        if not day.planned:
            rows.append(ft.Text(NO_EVENTS, color=colours.muted))
        rows.append(self.note_field)
        rows += [
            ft.Text(f"○  {title}", color=colours.muted, size=BODY_MEDIUM.size) for title in day.due
        ]
        rows += [ft.Text(f"✓  {title}", size=BODY_MEDIUM.size) for title in day.done]
        if day.bullets:
            plural = "s" if day.bullets != 1 else ""
            rows.append(
                ft.Text(
                    f"✎  {day.bullets} journal bullet{plural}",
                    color=colours.muted,
                    size=BODY_MEDIUM.size,
                )
            )
        self.control.controls = rows

    def _event(self, event: Event) -> ft.Control:
        return _line(
            event.time or ALL_DAY, event.title, self.colours, lambda: self.open_event(event),
            "Tap to change or delete it",
        )  # fmt: skip

    def _note(self, note: DayNote) -> ft.Control:
        return _line(
            NOTE_DOT, note.text, self.colours, lambda: self.open_note(note),
            "Tap to change or delete it",
        )  # fmt: skip


def _line(
    mark: str, text: str, colours: Palette, tapped: Callable[[], None], tip: str
) -> ft.Control:
    return ft.Container(
        content=ft.Row(
            [
                ft.Text(mark, size=12, color=roles(colours).accent_text, width=56),
                ft.Text(text, expand=True),
            ]
        ),
        padding=ft.Padding.symmetric(horizontal=SPACE_S, vertical=8),
        border_radius=CORNER_M,
        bgcolor=colours.surface,
        border=ft.Border.all(1, colours.border),
        tooltip=tip,
        on_click=lambda _e: tapped(),
    )
