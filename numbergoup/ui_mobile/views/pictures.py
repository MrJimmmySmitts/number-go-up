"""The app's pictures on the phone (Flet): the coin in a line of words, and the games' icons.

Flet's text can't hold a picture, so a line with coin in it becomes a row of its words
and the coin's picture (:func:`coin_line`), wrapping like text; a line without coin
stays a plain :class:`flet.Text`.
"""

from __future__ import annotations

from typing import Any

import flet as ft

from numbergoup.pictures import COIN, picture_png
from numbergoup.wording.coin import coin_pieces

COIN_SCALE = 1.2
"""How high the coin is drawn next to words, as a multiple of their size."""


def picture(name: str, size: float) -> ft.Image:
    """Return picture ``name`` (see :mod:`numbergoup.pictures`), ``size`` pixels square."""
    return ft.Image(
        picture_png(name),
        width=size,
        height=size,
        filter_quality=ft.FilterQuality.MEDIUM,  # smoothed: it's shown smaller than drawn
        semantics_label=name,
        data=name,
    )


def coin_line(text: str, size: float, **style: Any) -> ft.Control:
    """Return ``text`` at ``size`` (styled by ``style``, as :class:`flet.Text` takes it).

    Each coin sign in it is the coin's picture; with none it's a plain text.
    """
    pieces = coin_pieces(text)
    if None not in pieces:
        return ft.Text(text, size=size, **style)
    shown: list[ft.Control] = [
        picture(COIN, size * COIN_SCALE) if piece is None else ft.Text(piece, size=size, **style)
        for piece in pieces
    ]
    return ft.Row(
        shown,
        spacing=0,
        tight=True,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
