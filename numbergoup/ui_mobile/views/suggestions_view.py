"""Suggestions once the dailies are done, on the phone's Town Square.

Under "Everything's done" come a few more everyday things from the catalogue, the
same ones the computer shows, each with what it pays and **Did it**, and **Other
ideas** to deal others. Doing one adds it to the tasks and logs it, with its moment.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from numbergoup.design import BODY_LARGE, CORNER_M, SPACE_M, SPACE_S, SPACE_XS
from numbergoup.palette import rarity_colour
from numbergoup.pocket.words import (
    ALSO_DONE,
    ALSO_DONE_TIP,
    DID_IT,
    OTHER_IDEAS,
    gain_lines,
    idea_line,
)
from numbergoup.ui_mobile.views.moments import announce
from numbergoup.ui_mobile.views.pictures import coin_line

if TYPE_CHECKING:
    from numbergoup.catalogue import CatalogueItem
    from numbergoup.domain.progress import Outcome
    from numbergoup.ui_mobile.views.host import ScreenHost

IDEA_TEXT = 12
"""The size of a suggestion's second line, as a task row's."""


def suggestion_controls(host: ScreenHost, redraw: Callable[[], None]) -> list[ft.Control]:
    """Return the suggestions' heading, rows and Other ideas (none if nothing's left)."""
    items: list[CatalogueItem] = []
    if not host.attempt(lambda: items.extend(host.companion.suggestions())) or not items:
        return []
    colours = host.colours
    heading = ft.Text(ALSO_DONE, color=colours.muted, tooltip=ALSO_DONE_TIP)
    rows = [_row(host, item, redraw) for item in items]

    def more(_event: object) -> None:
        if host.attempt(host.companion.more_suggestions):
            host.sounds.play("dice")
        redraw()

    other = ft.TextButton(f"🎲  {OTHER_IDEAS}", on_click=more, data="other-ideas")
    return [heading, *rows, other]


def _row(host: ScreenHost, item: CatalogueItem, redraw: Callable[[], None]) -> ft.Control:
    """Return one suggestion: its title and what it pays, with Did it."""
    colours = host.colours
    colour = rarity_colour(item.rarity, colours)

    def did_it(_event: object) -> None:
        earned: list[Outcome] = []
        if host.attempt(lambda: earned.append(host.companion.do_suggestion(item.title))):
            announce(
                host, earned[0], f"{item.title}: +{earned[0].xp} XP", rising=gain_lines(earned[0])
            )
            host.show_coin()
        redraw()

    return ft.Container(
        ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(item.title, size=BODY_LARGE.size, weight=ft.FontWeight.W_600),
                        coin_line(idea_line(item), IDEA_TEXT, color=colour),
                    ],
                    spacing=SPACE_XS,
                    expand=True,
                ),
                ft.OutlinedButton(DID_IT, on_click=did_it, data=item.title, tooltip=DID_IT),
            ]
        ),
        padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_S),
        border=ft.Border.all(1, colours.border),
        border_radius=CORNER_M,
    )
