"""The Calendar tab: what's coming up, or the month with the picked day under it.

As on the desktop, it opens on **Coming up**: the next two weeks' events and day
notes, under Today, Tomorrow, Mon 14 Dec and so on; tapping an event opens it to
change or delete it, and tapping a note opens its day in the **Month**. The month
steps with the arrows, and its picked day (see
:mod:`~numbergoup.ui_mobile.views.calendar_month`) adds and changes events and
notes. **+ Event** adds one on the picked day (today, on Coming up).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from functools import partial

import flet as ft

from numbergoup.design import SPACE_S, roles
from numbergoup.domain.calendar import day_label, month_start, shift_month
from numbergoup.domain.day_notes import DayNote
from numbergoup.domain.events import Event
from numbergoup.ui_mobile.views.calendar_month import (
    ALL_DAY,
    NOTE_DOT,
    DaySection,
    month_grid,
)
from numbergoup.ui_mobile.views.event_form import EventForm, NoteForm
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.row_motion import Fresh
from numbergoup.ui_mobile.views.steady_rows import SteadyRows

TITLE = "Calendar"
COMING_UP = "coming"
MONTH = "month"
NOTHING_COMING = "Nothing coming up in the next two weeks."
EVENT_TIP = "Tap to change or delete it"
NOTE_TIP = "Tap to see its day"


class CalendarScreen:
    """The Calendar tab; :meth:`refresh` redraws it from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on Coming up."""
        self.host = host
        self.view = COMING_UP
        self.picked: date | None = None  # the month's picked day (today until one is picked)
        self.first: date | None = None  # the month shown
        self.list = ft.ListView(expand=True, spacing=8, padding=16)
        self.rows = SteadyRows(self.list)  # (a redraw sends only what changed)
        self.fresh = Fresh(host)  # (an event or note saved arrives lit; one deleted leaves)
        self.day = DaySection(
            host.colours,
            open_event=self.open_event,
            open_note=self.open_note,
            add_note=self.add_note,
            fresh=self.fresh,
        )
        self.control = self.list

    # ----- drawing -----

    def refresh(self) -> None:
        """Redraw the view showing."""
        today = self.host.companion.day_today()
        switch = ft.SegmentedButton(
            segments=[
                ft.Segment(value=COMING_UP, label="Coming up"),
                ft.Segment(value=MONTH, label="Month"),
            ],
            selected=[self.view],
            show_selected_icon=False,
        )
        switch.on_change = lambda _e: self.show_view(switch.selected[0])
        top = ft.Row(
            [
                switch,
                ft.FilledButton("+ Event", on_click=lambda _e: self.open_event(None)),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )
        body = self._coming_up(today) if self.view == COMING_UP else self._month(today)
        self.rows.show([top, *body])
        self.host.page.update()

    def _coming_up(self, today: date) -> list[ft.Control]:
        colours = self.host.colours
        days = self.host.companion.upcoming()
        if not days:
            return [ft.Text(NOTHING_COMING, color=colours.muted)]
        controls: list[ft.Control] = []
        for day in days:
            controls.append(
                ft.Text(
                    day_label(day.day, today).upper(),
                    size=11,
                    weight=ft.FontWeight.W_700,
                    color=roles(colours).accent_text if day.day == today else colours.muted,
                )
            )
            controls += [
                self.fresh.row(("event", event.id), self._event_line(event))
                for event in day.events
            ]
            controls += [
                self.fresh.row(
                    ("note", note.id),
                    self._line(NOTE_DOT, note.text, NOTE_TIP, partial(self.open_day, day.day)),
                )
                for note in day.notes
            ]
        return controls

    def _event_line(self, event: Event) -> ft.Control:
        return self._line(
            event.time or ALL_DAY, event.title, EVENT_TIP, lambda: self.open_event(event)
        )

    def _line(self, mark: str, text: str, tip: str, tapped: Callable[[], None]) -> ft.Control:
        colours = self.host.colours
        return ft.Container(
            content=ft.Row(
                [
                    ft.Text(mark, size=12, color=roles(colours).accent_text, width=56),
                    ft.Text(text, expand=True),
                ]
            ),
            padding=ft.Padding.symmetric(horizontal=12, vertical=SPACE_S),
            border_radius=12,
            bgcolor=colours.surface,
            border=ft.Border.all(1, colours.border),
            tooltip=tip,
            on_click=lambda _e: tapped(),
        )

    def _month(self, today: date) -> list[ft.Control]:
        picked = self.picked or today
        first = self.first or month_start(picked)
        companion = self.host.companion
        back = ft.IconButton(
            ft.Icons.CHEVRON_LEFT, tooltip="Last month", on_click=lambda _e: self.step(-1)
        )
        forward = ft.IconButton(
            ft.Icons.CHEVRON_RIGHT, tooltip="Next month", on_click=lambda _e: self.step(1)
        )
        title = ft.Text(
            f"{first:%B %Y}", weight=ft.FontWeight.W_600, expand=True,
            text_align=ft.TextAlign.CENTER,
        )  # fmt: skip
        stepper = ft.Row(
            [back, title, forward, ft.TextButton("Today", on_click=lambda _e: self.go_today())]
        )
        grid = month_grid(
            companion.calendar_month(first),
            month=first.month,
            today=today,
            picked=picked,
            colours=self.host.colours,
            pick=self.pick,
        )
        self.day.show(companion.calendar_day(picked), today)
        return [stepper, grid, ft.Divider(), self.day.control]

    # ----- moving about -----

    def show_view(self, view: str) -> None:
        """Show Coming up or the month."""
        self.view = MONTH if view == MONTH else COMING_UP
        self.refresh()

    def open_day(self, day: date) -> None:
        """Show ``day`` picked in its month."""
        self.picked, self.first, self.view = day, month_start(day), MONTH
        self.refresh()

    def pick(self, day: date) -> None:
        """Pick ``day`` (turning to its month if it's shown from the next or last)."""
        self.open_day(day)

    def step(self, months: int) -> None:
        """Turn the month back or on, picking its first day."""
        today = self.host.companion.day_today()
        first = shift_month(self.first or month_start(self.picked or today), months)
        self.open_day(today if month_start(today) == first else first)

    def go_today(self) -> None:
        """Turn to this month, with today picked."""
        self.open_day(self.host.companion.day_today())

    # ----- changing -----

    def open_event(self, event: Event | None) -> None:
        """Open the form for a new event (on the picked day) or for changing ``event``."""
        day = self.picked if self.view == MONTH and self.picked else None
        day = day or self.host.companion.day_today()
        EventForm(self.host, day, self.refresh, event, fresh=self.fresh).show()

    def open_note(self, note: DayNote) -> None:
        """Open the form for changing or deleting ``note``."""
        NoteForm(self.host, note, self.refresh, fresh=self.fresh).show()

    def add_note(self, text: str) -> None:
        """Write ``text`` on the picked day."""
        day = self.picked or self.host.companion.day_today()
        added: list[DayNote] = []
        if self.host.attempt(lambda: added.append(self.host.companion.add_day_note(day, text))):
            self.day.note_field.value = ""
            self.fresh.mark(("note", added[0].id))
            self.refresh()
