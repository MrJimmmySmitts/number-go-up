"""Press and hold a task to complete it: the ring fills while held, as on the desktop.

A pressed row lights its edge in its rarity's colour and, at Full Animations, sinks a
little; Epic and Legendary rows glow softly in their colour at rest.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

import flet as ft
from sketchkit.palette import Palette

from numbergoup.design import BODY_LARGE, CORNER_M, SPACE_M, SPACE_S, SPACE_XS
from numbergoup.domain.rarity import Rarity
from numbergoup.motion import SHORT_MS, Motion, duration, moves
from numbergoup.palette import rarity_colour
from numbergoup.ui_mobile.today import TodayTask
from numbergoup.ui_mobile.views.emblems import emblem_canvas
from numbergoup.wording.coin import coin_text

FRAME_SECONDS = 0.016
RING_SIZE = 34
PRESSED_SCALE = 0.97
"""How far a pressed row sinks, at Full Animations."""
RESTING_GLOW = {Rarity.EPIC: 0.35, Rarity.LEGENDARY: 0.5}
"""How strongly the rarest rows glow at rest, in their rarity's colour."""


def subtitle(item: TodayTask) -> str:
    """Return a task row's second line, such as ``Rare · +40 XP · 🪙 4 · MGT · ▲ 3``."""
    parts = [item.rarity.label, f"+{item.reward} XP", coin_text(item.coin)]
    if item.skills:
        parts.append(" ".join(skill.short for skill in item.skills))
    if item.streak:
        parts.append(f"▲ {item.streak}")
    return "  ·  ".join(parts)


def hold_row(
    page: ft.Page,
    item: TodayTask,
    colours: Palette,
    on_complete: Callable[[TodayTask], None],
    on_too_soon: Callable[[], None],
    *,
    on_press: Callable[[TodayTask], None] = lambda _item: None,
    on_let_go: Callable[[], None] = lambda: None,
    motion: Motion = Motion.FULL,
) -> ft.GestureDetector:
    """Return a task row that completes once held until its ring is full.

    ``on_press`` and ``on_let_go`` start and stop the charge-up sound;
    ``on_let_go`` runs only when a hold stops short. ``motion`` is the phone's
    Animations level: the pressed row sinks only at Full.
    """
    colour = rarity_colour(item.rarity, colours)
    ring = ft.ProgressRing(
        value=0, width=RING_SIZE, height=RING_SIZE, stroke_width=4, color=colour,
        bgcolor=colours.track,
    )  # fmt: skip
    holding = {"press": 0}

    async def charge(press: int) -> None:
        started = time.monotonic()
        while holding["press"] == press:
            fraction = (time.monotonic() - started) * 1000 / item.hold_ms
            if fraction >= 1:
                holding["press"] += 1
                ring.value = 1
                ring.update()
                on_complete(item)
                return
            ring.value = fraction
            ring.update()
            await asyncio.sleep(FRAME_SECONDS)

    def pressed(down: bool) -> None:
        row.border = ft.Border.all(1, colour if down else colours.border)
        if moves(motion):
            row.scale = PRESSED_SCALE if down else 1
        row.update()

    def press(_event: object) -> None:
        holding["press"] += 1
        pressed(True)
        on_press(item)
        page.run_task(charge, holding["press"])

    def let_go(_event: object) -> None:
        pressed(False)
        if ring.value is not None and ring.value < 1:
            holding["press"] += 1
            on_let_go()
            if ring.value > 0:
                ring.value = 0
                ring.update()
                on_too_soon()

    def scrolled(_event: object) -> None:
        pressed(False)
        holding["press"] += 1
        on_let_go()
        ring.value = 0
        ring.update()

    row = ft.Container(
        content=ft.Row(
            [
                ring,
                ft.Column(
                    [
                        ft.Text(item.title, size=BODY_LARGE.size, weight=ft.FontWeight.W_600),
                        ft.Text(subtitle(item), size=12, color=colour),
                    ],
                    spacing=SPACE_XS,
                    expand=True,
                ),
                *_pictures(item, colours),
            ],
            spacing=SPACE_M,
        ),
        padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_S),
        border_radius=CORNER_M,
        bgcolor=colours.surface,
        border=ft.Border.all(1, colours.border),
        shadow=_glow(item, colour),
        scale=1,
        animate_scale=duration(SHORT_MS, motion) or None,
    )
    return ft.GestureDetector(
        content=row, on_tap_down=press, on_tap_up=let_go, on_tap_cancel=scrolled
    )


EMBLEM_SIZE = 30


def _glow(item: TodayTask, colour: str) -> ft.BoxShadow | None:
    """Return a rare, unfinished row's soft glow in its rarity's ``colour``, else nothing."""
    strength = 0.0 if item.done else RESTING_GLOW.get(item.rarity, 0.0)
    if not strength:
        return None
    return ft.BoxShadow(blur_radius=SPACE_M, color=ft.Colors.with_opacity(strength, colour))


def _pictures(item: TodayTask, colours: Palette) -> list[ft.Control]:
    """Return a row's stat emblems and its category's picture, at its right-hand end."""
    if not item.skills:
        return []
    width = EMBLEM_SIZE * len(item.skills) + EMBLEM_SIZE * 0.15 * (len(item.skills) - 1)
    return [
        emblem_canvas(item.skills, colours, width=width, height=EMBLEM_SIZE, faded=item.done),
        ft.Text(item.category.glyph, size=16, tooltip=item.category.label),
    ]
