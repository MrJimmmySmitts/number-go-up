"""The Character card at the top of the phone's Town Square: level, XP and the stats.

Its first line (the level and title) folds it: folded, the card is that line alone.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import CORNER_L, SPACE_L, SPACE_S, TITLE_LARGE
from numbergoup.pocket.square import CHARACTER
from numbergoup.pocket.today import Today
from numbergoup.pocket.words import summary_text
from numbergoup.ui_mobile.views.emblems import stat_chips
from numbergoup.ui_mobile.views.fold_view import fold_row


def character_card(
    today: Today, colours: Palette, *, folded: bool, on_fold: Callable[[], None]
) -> ft.Control:
    """Return the Character card for ``today`` (just its title line when ``folded``)."""
    title = ft.Text(
        f"Level {today.level}  ·  {today.title}", size=TITLE_LARGE.size, weight=ft.FontWeight.W_700
    )
    lines: list[ft.Control] = [fold_row(title, folded, on_fold, colours, CHARACTER)]
    if not folded:
        lines += [
            ft.ProgressBar(
                value=today.fraction,
                color=colours.primary,
                bgcolor=colours.track,
                bar_height=8,
                border_radius=4,
            ),
            ft.Text(summary_text(today), size=12, color=colours.muted),
            *([stat_chips(today.stats, colours)] if today.stats else []),
        ]
    return ft.Container(
        content=ft.Column(lines, spacing=SPACE_S),
        padding=SPACE_L,
        border_radius=CORNER_L,
        bgcolor=colours.primary_soft,
    )
