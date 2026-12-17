"""Folding on the phone (the accordion): title rows that fold their section, and Show all.

A section of the Town Square folds to its title with a tap on it; the arrow at the end of
the title row says which way it goes. A folded section stays folded on this phone (see
:mod:`numbergoup.pocket.square`). A long list shows its first few, then :func:`show_more`.
"""

from __future__ import annotations

from collections.abc import Callable

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, TITLE_SMALL, roles

FOLD = "Fold"
UNFOLD = "Unfold"


def fold_row(
    title: ft.Control, folded: bool, on_tap: Callable[[], None], colours: Palette, key: str
) -> ft.Container:
    """Return ``title`` in a row with the fold arrow; a tap on it calls ``on_tap``.

    ``key`` names the section (the row's ``data``), so it can be found.
    """
    arrow = ft.Icons.EXPAND_MORE if folded else ft.Icons.EXPAND_LESS
    return ft.Container(
        content=ft.Row(
            [
                ft.Container(content=title, expand=True),
                ft.Icon(arrow, color=colours.muted, tooltip=UNFOLD if folded else FOLD),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        on_click=lambda _event: on_tap(),
        data=key,
    )


def fold_banner(
    text: str, folded: bool, on_tap: Callable[[], None], colours: Palette, key: str
) -> ft.Control:
    """Return a section's banner (its name in the highlight, over a line) that folds it.

    Folded, the banner has all its corners rounded, as it's all there is of the section.
    """
    name = ft.Text(text, size=TITLE_SMALL.size, weight=ft.FontWeight.W_600, color=colours.primary)
    corners = (
        ft.BorderRadius.all(CORNER_M)
        if folded
        else ft.BorderRadius.only(top_left=CORNER_M, top_right=CORNER_M)
    )
    return ft.Container(
        content=fold_row(name, folded, on_tap, colours, key),
        bgcolor=roles(colours).banner,
        border=ft.Border.only(bottom=ft.BorderSide(1, colours.primary)),
        border_radius=corners,
        padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_S),
    )


def show_more(hidden: int, expanded: bool, on_tap: Callable[[], None]) -> ft.Control:
    """Return the button under a cut-short list: Show all (``hidden`` more), or Show fewer."""
    if expanded:
        return ft.TextButton("Show fewer", icon=ft.Icons.EXPAND_LESS, on_click=lambda _e: on_tap())
    return ft.TextButton(
        f"Show all ({hidden} more)", icon=ft.Icons.EXPAND_MORE, on_click=lambda _e: on_tap()
    )
