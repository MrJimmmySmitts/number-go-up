"""What a task earned, rising off it: ``+40 XP · +🪙 4`` floats up from where it was held.

On the phone a task done said what it earned in a one-line pop-up at the foot of the
screen, away from the task. Now the gain rises from the finger that held the task (or
the middle of the screen, for one done elsewhere), in a pill of the theme's colours, and
fades as it goes, with the coins bursting beside it. It sits in the page's overlay and
ignores touches; two implicit animations carry it, so little is sent. At Reduced it
fades where it appears without moving; at Off there's no floating, and the gain is said
in the usual pop-up instead (the words must still be seen).
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import flet as ft

from numbergoup.design import (
    BODY_LARGE,
    BODY_MEDIUM,
    CORNER_FULL,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
    SPACE_XXL,
    roles,
)
from numbergoup.motion import LONG_MS, Motion, moves
from numbergoup.ui_mobile.views.pictures import coin_line

if TYPE_CHECKING:
    from numbergoup.ui_mobile.views.host import ScreenHost

RISE = SPACE_XXL * 3
"""How far the gain rises, in pixels."""
RISE_MS = LONG_MS * 3
"""How long it takes to rise and fade (a beat longer than the coins' burst)."""
HOLD_SHARE = 0.4
"""How much of its rise it stays fully seen before it starts to fade."""
WIDTH = 280
"""The pill's room, in pixels: the gain is centred in it."""
ABOVE = SPACE_XXL * 2
"""How far above the finger it starts, so the finger doesn't hide it."""


def float_gain(
    host: ScreenHost, lines: tuple[str, ...], at: tuple[float, float] | None = None
) -> ft.Stack | None:
    """Float ``lines`` (the gain, then any marks) up from ``at`` (the page's middle if none).

    Returns the overlay holding it (gone once it has faded), or ``None`` at Off, where
    the lines are said in a pop-up instead.
    """
    motion = host.motion
    if motion is Motion.OFF:
        host.toast("  ·  ".join(lines))
        return None
    page = host.page
    width = float(page.width or 0) or 400.0
    height = float(page.height or 0) or 800.0
    x, y = at if at is not None else (width / 2, height / 2)
    left = min(max(x - WIDTH / 2, 0.0), max(width - WIDTH, 0.0))
    pill = _pill(host, lines)
    holder = ft.Container(
        pill,
        left=left,
        top=max(y - ABOVE, 0.0),
        width=WIDTH,
        alignment=ft.Alignment.CENTER,
        opacity=1,
        ignore_interactions=True,
        animate_position=ft.Animation(RISE_MS, ft.AnimationCurve.EASE_OUT)
        if moves(motion)
        else None,
        animate_opacity=ft.Animation(round(RISE_MS * (1 - HOLD_SHARE)), ft.AnimationCurve.EASE_IN),
    )
    layer = ft.Stack([holder], expand=True)
    page.overlay.append(layer)
    page.update()
    page.run_task(_rise, host, layer, holder, moves(motion))
    return layer


def _pill(host: ScreenHost, lines: tuple[str, ...]) -> ft.Control:
    """Return the gain in a pill: the first line big and bold, the marks under it."""
    colours = host.colours
    accent = roles(colours).accent_text
    texts = [coin_line(lines[0], BODY_LARGE.size, weight=ft.FontWeight.W_700, color=accent)]
    texts += [
        coin_line(line, BODY_MEDIUM.size, weight=ft.FontWeight.W_600, color=colours.text)
        for line in lines[1:]
    ]
    return ft.Container(
        ft.Column(
            texts, spacing=SPACE_XS, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER
        ),
        padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_S),
        border_radius=CORNER_FULL,
        bgcolor=colours.surface,
        border=ft.Border.all(1, accent),
    )


async def _rise(host: ScreenHost, layer: ft.Stack, holder: ft.Container, moving: bool) -> None:
    """Rise (at Full) and fade, then take the overlay away."""
    if moving:
        holder.top = float(holder.top or 0) - RISE
        layer.update()
    await asyncio.sleep(RISE_MS * HOLD_SHARE / 1000)
    holder.opacity = 0
    layer.update()
    await asyncio.sleep(RISE_MS * (1 - HOLD_SHARE) / 1000)
    if layer in host.page.overlay:
        host.page.overlay.remove(layer)
        host.page.update()
