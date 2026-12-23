"""The phone's Theme screen: its colours, its Animations, the board's list and a game's controls.

As on the desktop, a theme is a dark background lit by a highlight; each choice is a
swatch drawn in its own colours and applies at once. Animations are Full, Reduced or
Off, said in words beside each choice. Then, how many tasks the Bounty Board's list shows
before Show all, and which controls Magical Locks is played with. All
of them stay on this phone. Tapping the heading a few times shows a button that replays
Magical Locks' tour of its modes, for testing it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

from numbergoup.design import (
    BODY_MEDIUM,
    CORNER_M,
    HEADLINE,
    LABEL_MEDIUM,
    SPACE_L,
    SPACE_S,
    SPACE_XL,
)
from numbergoup.games.cabinets import Cabinet
from numbergoup.motion import Motion
from numbergoup.palette import Background, Highlight, choices_of, theme
from numbergoup.pocket.square import LIMITS, limit_label
from numbergoup.shelf.locks_controls import LocksControls

if TYPE_CHECKING:
    from numbergoup.ui_mobile.views.host import ScreenHost

REPLAY = "Replay modes tour"
TAPS = 5
"""How many taps on the heading show the button that replays Magical Locks' tour."""
SWATCH_WIDTH = 96
SWATCH_HEIGHT = 72
CONTROLS_HINT = "Magical Locks controls"
LIMIT_HINT = "Tasks the Bounty Board shows before Show all"
HINTS = {
    Motion.FULL: "Every animation",
    Motion.REDUCED: "Nothing moves across the screen; fades stay, made short",
    Motion.OFF: "No animations at all",
}


def swatch(label: str, background: Background, highlight: Highlight, chosen: bool) -> ft.Control:
    """Return a small picture of ``background`` lit by ``highlight``, named ``label``."""
    palette = theme(background, highlight)
    return ft.Column(
        [
            ft.Container(
                content=ft.Column(
                    [
                        ft.Container(height=SPACE_S * 2, bgcolor=palette.primary_soft),
                        ft.Container(height=2, bgcolor=palette.primary),
                    ],
                    spacing=0,
                ),
                width=SWATCH_WIDTH,
                height=SWATCH_HEIGHT,
                bgcolor=palette.surface,
                border_radius=CORNER_M,
                border=ft.Border.all(*((2, palette.primary) if chosen else (1, palette.border))),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            ),
            ft.Text(label, size=LABEL_MEDIUM.size, text_align=ft.TextAlign.CENTER),
        ],
        spacing=SPACE_S,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        width=SWATCH_WIDTH,
    )


def theme_screen(host: ScreenHost) -> ft.Control:
    """Return the Theme screen for the open profile on this phone."""
    companion = host.companion
    background, highlight = choices_of(host.colours)
    level = host.motion

    def pick(new_background: Background, new_highlight: Highlight) -> None:
        if host.attempt(lambda: companion.set_theme(new_background, new_highlight)):
            host.show_theme()

    def animate(event: ft.Event[ft.RadioGroup]) -> None:
        chosen = Motion(event.control.value)
        if host.attempt(lambda: companion.set_motion(chosen)):
            host.show_theme()

    backgrounds: list[ft.Control] = [
        ft.GestureDetector(
            content=swatch(choice.label, choice, highlight, choice is background),
            on_tap=lambda _e, c=choice: pick(c, highlight),
        )
        for choice in Background
    ]
    highlights: list[ft.Control] = [
        ft.GestureDetector(
            content=swatch(choice.label, background, choice, choice is highlight),
            on_tap=lambda _e, c=choice: pick(background, c),
        )
        for choice in Highlight
    ]

    def cap(event: ft.Event[ft.RadioGroup]) -> None:
        chosen = int(event.control.value or 0)
        if host.attempt(lambda: companion.set_board_limit(chosen)):
            host.show_theme()

    limits = ft.RadioGroup(
        content=ft.Row(
            [ft.Radio(value=str(limit), label=limit_label(limit)) for limit in LIMITS],
            wrap=True,
            spacing=SPACE_S,
        ),
        value=str(companion.board_limit()),
        on_change=cap,
    )

    def play_with(event: ft.Event[ft.RadioGroup]) -> None:
        chosen = LocksControls(event.control.value)
        if host.attempt(lambda: companion.set_locks_controls(chosen)):
            host.show_theme()

    controls_choice = ft.RadioGroup(
        content=ft.Column(
            [
                ft.Radio(value=way.value, label=f"{way.label}: {way.hint(touch=True)}")
                for way in LocksControls
            ],
            spacing=SPACE_S,
        ),
        value=companion.locks_controls().value,
        on_change=play_with,
    )
    motions = ft.RadioGroup(
        content=ft.Column(
            [
                ft.Radio(value=choice.value, label=f"{choice.label}: {HINTS[choice]}")
                for choice in Motion
            ],
            spacing=SPACE_S,
        ),
        value=level.value,
        on_change=animate,
    )
    replay = ft.OutlinedButton(
        REPLAY, visible=False, on_click=lambda _e: host.show_game(Cabinet.MINES, tour=True)
    )
    taps = [0]

    def tapped() -> None:
        taps[0] += 1
        if taps[0] >= TAPS and not replay.visible:
            replay.visible = True
            host.page.update()

    controls: list[ft.Control] = [
        ft.Container(
            ft.Text("Theme", size=HEADLINE.size, font_family="serif"),
            on_click=lambda _e: tapped(),
        ),
        replay,
        ft.Text("Background", size=BODY_MEDIUM.size, color=host.colours.muted),
        ft.Row(backgrounds, wrap=True, spacing=SPACE_L, run_spacing=SPACE_L),
        ft.Text("Highlight", size=BODY_MEDIUM.size, color=host.colours.muted),
        ft.Row(highlights, wrap=True, spacing=SPACE_L, run_spacing=SPACE_L),
        ft.Text("Animations", size=BODY_MEDIUM.size, color=host.colours.muted),
        motions,
        ft.Text(LIMIT_HINT, size=BODY_MEDIUM.size, color=host.colours.muted),
        limits,
        ft.Text(CONTROLS_HINT, size=BODY_MEDIUM.size, color=host.colours.muted),
        controls_choice,
        ft.TextButton("Back", icon=ft.Icons.ARROW_BACK, on_click=lambda _e: host.show_main()),
    ]
    return ft.Container(
        content=ft.Column(controls, spacing=SPACE_L, scroll=ft.ScrollMode.AUTO),
        padding=SPACE_XL,
        expand=True,
    )
