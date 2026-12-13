"""The Bounty Board's own controls on the phone: its switches and a duty not due today.

The Town Square (:mod:`~numbergoup.ui_mobile.views.square_view`) puts these
above and among its task rows; the rows that can be done are hold rows
(:mod:`~numbergoup.ui_mobile.views.hold`).
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import BODY_LARGE, CORNER_M, LABEL_SMALL, SPACE_M, SPACE_S, SPACE_XS, roles
from numbergoup.pocket.board import WeekDuty
from numbergoup.pocket.words import NEW_SET, NEW_SET_TIP, subtitle
from numbergoup.ui_mobile.views.pictures import coin_line


def choice_switch(
    names: dict[str, str], chosen: str, on_choose: Callable[[str], None], data: str
) -> ft.SegmentedButton:
    """Return a switch between ``names`` (key to label), on ``chosen``.

    Choosing one calls ``on_choose`` with its key; ``data`` names the switch
    (``list`` or ``side``).
    """
    switch = ft.SegmentedButton(
        segments=[ft.Segment(value=key, label=label) for key, label in names.items()],
        selected=[chosen],
        show_selected_icon=False,
        data=data,
    )
    switch.on_change = lambda _event: on_choose(switch.selected[0])
    return switch


def badge(text: str, colour: str) -> ft.Control:
    """Return a duty's small badge (``TODAY``, ``THU``, ``MISSED MON``)."""
    return ft.Container(
        content=ft.Text(text, size=LABEL_SMALL.size, weight=ft.FontWeight.W_700, color=colour),
        padding=ft.Padding.symmetric(horizontal=SPACE_S, vertical=SPACE_XS),
        border_radius=8,
        border=ft.Border.all(1, colour),
    )


def badge_colour(duty: WeekDuty, colours: Palette) -> str:
    """Return a duty's badge colour: today's in the main colour, missed in red, later muted."""
    if duty.late:
        return colours.red
    return colours.muted if duty.due else roles(colours).accent_text


def waiting_row(
    duty: WeekDuty, colours: Palette, on_tap: Callable[[WeekDuty], None]
) -> ft.Control:
    """Return a duty that isn't due today: shown, but not held (tapping says when it's due)."""
    return ft.Container(
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(duty.task.title, size=BODY_LARGE.size, color=colours.muted),
                        coin_line(subtitle(duty.task), 12, color=colours.muted),
                    ],
                    spacing=SPACE_XS,
                    expand=True,
                ),
                badge(duty.badge, badge_colour(duty, colours)),
            ],
            spacing=SPACE_M,
        ),
        padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_S),
        border_radius=CORNER_M,
        border=ft.Border.all(1, colours.border),
        on_click=lambda _event: on_tap(duty),
    )


def new_set_button(on_click: Callable[[], None]) -> ft.Control:
    """Return the button that deals a new set of challenges."""
    return ft.OutlinedButton(
        NEW_SET, icon=ft.Icons.CASINO, tooltip=NEW_SET_TIP, on_click=lambda _event: on_click()
    )
