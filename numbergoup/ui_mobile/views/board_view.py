"""The Adventurer's Board's own controls on the phone: the view switch and a duty not due today.

The Town Square (:mod:`~numbergoup.ui_mobile.views.square_view`) puts these
above and among its task rows; the rows that can be done are hold rows
(:mod:`~numbergoup.ui_mobile.views.hold`).
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import BODY_LARGE, CORNER_M, LABEL_SMALL, SPACE_M, SPACE_S, SPACE_XS, roles
from numbergoup.square.stored import BOARD_VIEWS
from numbergoup.ui_mobile.board import VIEW_NAMES, WeekDuty
from numbergoup.ui_mobile.views.hold import subtitle

NEW_SET = "New set"
NEW_SET_TIP = "Deal a new set of today's challenges"
NO_DUTIES = "No weekly duties yet. Give a task its days on the computer."
ALL_DONE_DUTIES = "All caught up on this week's duties."
NO_CHALLENGES = "No challenges left today. Deal a new set for more."


def view_switch(view: str, on_choose: Callable[[str], None]) -> ft.SegmentedButton:
    """Return the Daily / Weekly / Challenges switch, on ``view``; choosing calls ``on_choose``."""
    switch = ft.SegmentedButton(
        segments=[ft.Segment(value=key, label=VIEW_NAMES[key]) for key in BOARD_VIEWS],
        selected=[view],
        show_selected_icon=False,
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
    if not duty.due:
        return roles(colours).accent_text
    return colours.red if duty.badge.startswith("MISSED") else colours.muted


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
                        ft.Text(subtitle(duty.task), size=12, color=colours.muted),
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
