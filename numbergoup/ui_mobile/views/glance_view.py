"""The Town Square's widgets on the phone: Coming up, the latest note and the Coffers.

Each is a small card (:mod:`numbergoup.pocket.glance` reads what's in them) that taps
through to its own screen; the Coffers' card has **+ Expense**, the quickest thing done
there. A widget with nothing to show is left out, so a new profile's Town Square stays
plain.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from numbergoup.design import (
    BODY_MEDIUM,
    CORNER_M,
    CORNER_XS,
    LABEL_SMALL,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
    roles,
)
from numbergoup.domain.budget import Flow
from numbergoup.domain.calendar import day_label
from numbergoup.domain.money import format_amount
from numbergoup.domain.outline import bullet_line
from numbergoup.licensing import Feature
from numbergoup.palette import note_colour
from numbergoup.pocket.glance import Coffers, Glance
from numbergoup.ui_mobile.views.budget_forms import MoneyForm
from numbergoup.ui_mobile.views.calendar_month import ALL_DAY, NOTE_DOT
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.notes_view import PHONE_INDENT
from numbergoup.ui_mobile.views.places import CALENDAR, COFFERS, NOTES
from numbergoup.ui_mobile.views.row_motion import Fresh

COMING_UP = "COMING UP"
COFFERS_KEY = "coffers"
"""The Coffers' widget's key among the Town Square's rows."""
NOTE_LINES = 2
"""How many of the latest note's bullets its widget shows."""
HALF = 6
"""A small widget's share of a row's 12 columns: two side by side."""


def glance_widgets(
    host: ScreenHost, glance: Glance, redraw: Callable[[], None], fresh: Fresh
) -> list[ft.Control]:
    """Return the Town Square's widgets for ``glance`` (``redraw`` after + Expense).

    The Coffers' card is ``fresh``'s :data:`COFFERS_KEY` row, so money out makes it glow.
    """
    found: list[ft.Control] = []
    if glance.coming:
        found.append(_coming(host, glance))
    small: list[ft.Control] = []
    if glance.note is not None:
        small.append(_note(host, glance))
    if glance.coffers is not None:
        small.append(fresh.row(COFFERS_KEY, _coffers(host, glance.coffers, redraw, fresh)))
    if small:
        for widget in small:
            widget.col = HALF if len(small) > 1 else HALF * 2
        found.append(ft.ResponsiveRow(small, spacing=SPACE_S, run_spacing=SPACE_S))
    return found


def _card(
    host: ScreenHost, lines: list[ft.Control], place: str, tip: str, *, edge: str | None = None
) -> ft.Container:
    """Return a widget's card: ``lines`` in a box that opens ``place`` when tapped."""
    colours = host.colours
    return ft.Container(
        ft.Column(lines, spacing=SPACE_XS, tight=True),
        padding=SPACE_M,
        border_radius=CORNER_M,
        bgcolor=colours.surface,
        border=ft.Border.all(1, edge or colours.border),
        on_click=lambda _e: host.go(place),
        tooltip=tip,
    )


def _heading(host: ScreenHost, text: str) -> ft.Control:
    return ft.Text(
        text,
        size=LABEL_SMALL.size,
        weight=ft.FontWeight.W_700,
        color=roles(host.colours).accent_text,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
    )


def _coming(host: ScreenHost, glance: Glance) -> ft.Control:
    colours = host.colours
    today = host.companion.day_today()
    lines: list[ft.Control] = [_heading(host, COMING_UP)]
    for day in glance.coming:
        marks = [(event.time or ALL_DAY, event.title) for event in day.events]
        marks += [(NOTE_DOT, note.text) for note in day.notes]
        for index, (mark, text) in enumerate(marks):
            lines.append(
                ft.Row(
                    [
                        ft.Text(
                            day_label(day.day, today) if index == 0 else "",
                            size=BODY_MEDIUM.size,
                            color=colours.muted,
                            width=SPACE_M * 6,
                        ),
                        ft.Text(mark, size=BODY_MEDIUM.size, color=colours.muted),
                        ft.Text(
                            text,
                            size=BODY_MEDIUM.size,
                            expand=True,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=SPACE_S,
                )
            )
    return _card(host, lines, CALENDAR, "Today's and tomorrow's plans: tap for the Calendar")


def _note(host: ScreenHost, glance: Glance) -> ft.Control:
    note = glance.note
    assert note is not None  # (only made for a note)
    rest = note.body()
    lines: list[ft.Control] = [_heading(host, note.heading.upper())]
    lines += [
        ft.Text(
            bullet_line(level, text, PHONE_INDENT),
            size=BODY_MEDIUM.size,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        for level, text in rest[:NOTE_LINES]
    ]
    if len(rest) > NOTE_LINES:
        lines.append(
            ft.Text(
                f"+{len(rest) - NOTE_LINES} more", size=LABEL_SMALL.size, color=host.colours.muted
            )
        )
    edge = note_colour(note.colour, host.colours)
    return _card(host, lines, NOTES, "Your latest note: tap for every note", edge=edge)


def _coffers(
    host: ScreenHost, coffers: Coffers, redraw: Callable[[], None], fresh: Fresh
) -> ft.Control:
    colours = host.colours
    lines: list[ft.Control] = [
        _heading(host, f"COFFERS · {coffers.first:%B}".upper()),
        ft.Text(
            f"In {format_amount(coffers.money_in)}  Out {format_amount(coffers.money_out)}",
            size=BODY_MEDIUM.size,
        ),
    ]
    goal = coffers.goal
    if goal is not None:
        lines += [
            ft.Text(
                f"{goal.goal.name} · {round(goal.share * 100)}%",
                size=BODY_MEDIUM.size,
                color=colours.muted,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.ProgressBar(
                value=goal.share,
                color=colours.green,
                bgcolor=colours.track,
                bar_height=SPACE_XS * 2,
                border_radius=CORNER_XS,
            ),
        ]
    if Feature.COFFERS not in host.companion.locked_features():
        lines.append(
            ft.TextButton(
                "+ Expense",
                on_click=lambda _e: MoneyForm(
                    host, Flow.SPENDING, redraw, fresh=fresh, glow=COFFERS_KEY
                ).show(),
                tooltip="Money out, today",
            )
        )
    return _card(host, lines, COFFERS, "This month's money: tap for the Coffers")
