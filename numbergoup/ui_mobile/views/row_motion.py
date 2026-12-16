"""Rows that show what happened to them, instead of a pop-up saying it.

A row just added, changed or brought back *arrives*: it's drawn lit in the highlight's
soft tint, which fades to nothing (an implicit animation, so one small update). A row
deleted *leaves*: it fades out (and slides away, at Full Animations) before the list is
drawn without it. At Off nothing animates: the row is simply there, or gone.

A screen marks what's fresh with a :class:`Fresh` and wraps each row it draws with
:meth:`Fresh.row`; the rows it wraps are kept by key, so :meth:`Fresh.leave` can find one.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Hashable, Iterable

import flet as ft

from numbergoup.design import CORNER_M
from numbergoup.motion import LONG_MS, MEDIUM_MS, duration, moves
from numbergoup.ui_mobile.views.host import ScreenHost

GLOW_MS = LONG_MS * 3
"""How long a fresh row's glow takes to fade: long enough to be seen, a moment."""
LEAVE_SLIDE = 1.0
"""How far a leaving row slides, in its own widths (to the right, at Full)."""
SETTLE_SECONDS = 0.05
"""How long a fresh row stays lit before it starts to fade: one frame or so, once it's shown."""


class Fresh:
    """What's fresh on a screen (to arrive lit), and its rows by key (to leave)."""

    def __init__(self, host: ScreenHost) -> None:
        """Start with nothing fresh."""
        self.host = host
        self.keys: set[Hashable] = set()
        self.rows: dict[Hashable, ft.Container] = {}
        self._going: Hashable | None = None

    def mark(self, *keys: Hashable) -> None:
        """Have the rows of ``keys`` arrive lit when they're next drawn."""
        self.keys.update(keys)

    def mark_all(self, keys: Iterable[Hashable]) -> None:
        """Have every row of ``keys`` arrive lit."""
        self.keys.update(keys)

    def row(self, key: Hashable, control: ft.Control) -> ft.Container:
        """Return ``control`` in a box kept by ``key``: lit, then fading, if it's fresh."""
        ms = duration(GLOW_MS, self.host.motion)
        box = ft.Container(
            control,
            border_radius=CORNER_M,
            animate=ft.Animation(ms, ft.AnimationCurve.EASE_OUT) if ms else None,
            animate_opacity=duration(MEDIUM_MS, self.host.motion) or None,
            animate_offset=duration(MEDIUM_MS, self.host.motion)
            if moves(self.host.motion)
            else None,
        )
        self.rows[key] = box
        if key in self.keys:
            self.keys.discard(key)
            if ms:
                box.bgcolor = self.host.colours.primary_soft
                self.host.page.run_task(_fade, box)
        return box

    def going(self, key: Hashable) -> None:
        """Have the row of ``key`` leave before the redraw :meth:`after` makes (it was deleted)."""
        self._going = key

    def after(self, redraw: Callable[[], None]) -> Callable[[], None]:
        """Return ``redraw``, first letting a row marked :meth:`going` leave (a form's done)."""

        def run() -> None:
            key, self._going = self._going, None
            if key is None:
                redraw()
            else:
                self.leave(key, redraw)

        return run

    def leave(self, key: Hashable, then: Callable[[], None]) -> None:
        """Fade (and slide) the row of ``key`` away, then run ``then`` (which redraws)."""
        box = self.rows.pop(key, None)
        ms = duration(MEDIUM_MS, self.host.motion)
        if box is None or not ms:
            then()
            return
        box.opacity = 0
        if moves(self.host.motion):
            box.offset = ft.Offset(LEAVE_SLIDE, 0)
        try:
            box.update()
        except RuntimeError:  # (not on the page: nothing to see leave)
            then()
            return

        async def gone() -> None:
            await asyncio.sleep(ms / 1000)
            then()

        self.host.page.run_task(gone)


async def _fade(box: ft.Container) -> None:
    """Let a lit row be seen, then fade its light out."""
    await asyncio.sleep(SETTLE_SECONDS)
    box.bgcolor = ft.Colors.TRANSPARENT
    try:
        box.update()
    except RuntimeError:  # (gone from the page already)
        return
