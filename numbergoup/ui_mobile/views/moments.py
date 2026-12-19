"""Moments on the phone: the sound, the message and the coins for something done.

:func:`announce` plays what was earned and shows it as
:func:`~numbergoup.wording.moments.moment_of` says, as the desktop does: an
inline moment is the usual one-line toast, a brief one a coloured pop-up that
goes by itself, and a lasting one (a whole quest) a dialog kept until it's
closed; a task's gain floats up off it instead of the one-line pop-up. Coins
burst up from the middle of the screen at Full Animations (in the page's overlay,
two implicit animations per burst, so little is sent); at Reduced one coin shows
and fades without moving, and at Off there are none.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

import flet as ft

from numbergoup.coin_burst import (
    BURST_MS,
    COIN_SIZE,
    PEAK,
    CoinPath,
    coin_paths,
    place,
    reach,
)
from numbergoup.design import BODY_MEDIUM, CORNER_L, SMALLEST_TEXT, SPACE_L, SPACE_S, SPACE_XS
from numbergoup.motion import Motion, moves
from numbergoup.pictures import COIN
from numbergoup.ui_mobile.views.gain_float import float_gain
from numbergoup.ui_mobile.views.pictures import coin_line, picture
from numbergoup.wording.moments import Moment, Showing, moment_of

if TYPE_CHECKING:
    from numbergoup.domain.progress import Outcome
    from numbergoup.ui_mobile.views.host import ScreenHost

BRIEF_SECONDS = 4
"""How long a brief moment's pop-up stays."""


def announce(
    host: ScreenHost,
    outcome: Outcome,
    said: str = "",
    *,
    rising: tuple[str, ...] = (),
    at: tuple[float, float] | None = None,
) -> Moment:
    """Play ``outcome``'s sound and show it, with ``said`` (one line) for an inline moment.

    A pop-up or a dialog shows ``said`` after the moment's own lines, unless it's empty: a
    milestone or a secret found has nothing to add to them.

    Given ``rising`` (a task's gain, :func:`~numbergoup.pocket.words.gain_lines`), an
    inline moment floats it up from ``at`` instead of saying ``said`` in a pop-up
    (:func:`~numbergoup.ui_mobile.views.gain_float.float_gain`).
    """
    host.sounds.reward(outcome)
    moment = moment_of(outcome)
    if moment.showing is Showing.INLINE and rising:
        float_gain(host, rising, at)
    elif moment.showing is Showing.INLINE:
        host.toast(said)
    elif moment.showing is Showing.BRIEF:
        host.page.show_dialog(_pop_up(host, moment, said))
    else:
        host.page.show_dialog(_dialog(host, moment, said))
    burst(host, moment.coins)
    return moment


def _lines(moment: Moment, said: str, colour: str) -> list[ft.Control]:
    """Return a moment's heading over its lines and ``said``, in ``colour``."""
    heading = ft.Text(moment.heading, size=SMALLEST_TEXT, weight=ft.FontWeight.W_700, color=colour)
    size = BODY_MEDIUM.size
    lines = [
        coin_line(line, size, weight=ft.FontWeight.W_600, color=colour) for line in moment.lines
    ]
    if said:
        lines.append(coin_line(said, size, color=colour))
    return [heading, *lines]


def _pop_up(host: ScreenHost, moment: Moment, said: str) -> ft.SnackBar:
    """Return a brief moment's pop-up: its headings, lines and ``said``, in the theme's colour."""
    colours = host.colours
    return ft.SnackBar(
        ft.Column(_lines(moment, said, colours.on_primary), spacing=SPACE_XS, tight=True),
        bgcolor=colours.primary,
        duration=ft.Duration(seconds=BRIEF_SECONDS),
        behavior=ft.SnackBarBehavior.FLOATING,
        shape=ft.RoundedRectangleBorder(radius=CORNER_L),
        padding=SPACE_L,
    )


def _dialog(host: ScreenHost, moment: Moment, said: str) -> ft.AlertDialog:
    """Return a lasting moment's dialog, kept until its button closes it."""
    colours = host.colours
    dialog = ft.AlertDialog(
        title=ft.Text(moment.heading, weight=ft.FontWeight.W_700, color=colours.amber),
        content=ft.Column(
            [
                coin_line(line, BODY_MEDIUM.size, color=colours.text)
                for line in (*moment.lines, said)
                if line
            ],
            spacing=SPACE_S,
            tight=True,
        ),
        bgcolor=colours.surface,
    )

    def close(_event: object) -> None:
        host.page.pop_dialog()

    dialog.actions = [ft.FilledButton("Huzzah!", on_click=close, tooltip="Close it")]
    return dialog


def _coin(left: float, top: float, motion: Motion) -> ft.Container:
    """Return one coin at ``left``, ``top``, ready to move as ``motion`` allows."""
    return ft.Container(
        picture(COIN, COIN_SIZE),
        left=left,
        top=top,
        opacity=1,
        ignore_interactions=True,
        animate_position=None if not moves(motion) else ft.Animation(0),
        animate_opacity=ft.Animation(BURST_MS // 2) if motion is not Motion.OFF else None,
    )


def burst(host: ScreenHost, count: int) -> ft.Stack | None:
    """Burst ``count`` coins up from the middle of the screen, as the Animations level allows.

    Returns the overlay holding them (gone again once they've landed), or ``None``
    when nothing bursts.
    """
    motion = host.motion
    if count <= 0 or motion is Motion.OFF:
        return None
    page = host.page
    width = float(page.width or 0) or 400.0
    height = float(page.height or 0) or 800.0
    middle_x, middle_y = width / 2 - COIN_SIZE / 2, height / 2
    paths = coin_paths(1 if not moves(motion) else count)
    coins = [_coin(middle_x, middle_y, motion) for _ in paths]
    shown: list[ft.Control] = list(coins)
    layer = ft.Stack(shown, expand=True)  # each coin ignores touches
    page.overlay.append(layer)
    page.update()
    flight = Flight(layer, coins, paths, (middle_x, middle_y), moves(motion))
    page.run_task(_fly, host, flight)
    return layer


@dataclass(frozen=True)
class Flight:
    """One burst on its way: its overlay, its coins and their paths, where they start."""

    layer: ft.Stack
    coins: list[ft.Container]
    paths: list[CoinPath]
    start: tuple[float, float]
    moving: bool
    """Whether the coins fly (Full), or one fades where it is (Reduced)."""


async def _fly(host: ScreenHost, flight: Flight) -> None:
    """Move the coins up to their peak, then down as they fade; then take them away."""
    layer, coins, paths, start = flight.layer, flight.coins, flight.paths, flight.start
    distance = reach(len(paths))
    rise_ms = round(BURST_MS * PEAK)
    if flight.moving:
        for coin, path in zip(coins, paths, strict=True):
            at = place(path, PEAK, distance)
            coin.animate_position = ft.Animation(rise_ms, ft.AnimationCurve.EASE_OUT)
            coin.left, coin.top = start[0] + at.x, start[1] + at.y
        layer.update()
        await asyncio.sleep(rise_ms / 1000)
        for coin, path in zip(coins, paths, strict=True):
            at = place(path, 1.0, distance)
            coin.animate_position = ft.Animation(BURST_MS - rise_ms, ft.AnimationCurve.EASE_IN)
            coin.left, coin.top = start[0] + at.x, start[1] + at.y
            coin.opacity = 0
        layer.update()
        await asyncio.sleep((BURST_MS - rise_ms) / 1000)
    else:  # Reduced: the coin fades where it is
        for coin in coins:
            coin.opacity = 0
        layer.update()
        await asyncio.sleep(BURST_MS / 2000)
    if layer in host.page.overlay:
        host.page.overlay.remove(layer)
        host.page.update()
