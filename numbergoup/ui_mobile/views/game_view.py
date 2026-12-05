"""A game on the phone: its figures, the play area, its controls, Pause, New game and help.

The play area (:class:`~numbergoup.ui_mobile.arcade.board.Board`) is inside a
gesture detector. While the screen is up, a loop on the page's event loop moves
the game on by the time between frames (about 60 a second, fewer if the phone
can't keep up) and redraws it with the shared drawing (:mod:`numbergoup.drawing`),
updating only the canvases and figures that changed (a still frame sends
nothing): zoomed and moved, for a game bigger than the screen, with a map of
the whole in the corner. Taps and presses and
holds go to the game as its spec says; so do the controls under the play area,
kept there so a finger doesn't cover the game: arrow buttons (Snake), a strip
to slide along (Brick Breaker's paddle), or buttons (Pinball's). Where the spec
says, a tap on the play area once it's over starts again (and plays on). A game
with variants (such as difficulties) gets a button for each, the one last
picked remembered. How to play is behind the help button, in a pop-up. A
finished game is noted, and syncs like everything else. The frames drawn a
second show faintly, to see how the phone keeps up.

Each concern is its own part in :mod:`numbergoup.ui_mobile.views.game_parts`:
:class:`~numbergoup.ui_mobile.views.game_parts.clock.GameClock`,
:class:`~numbergoup.ui_mobile.views.game_parts.records.GameRecords`,
:class:`~numbergoup.ui_mobile.views.game_parts.touches.PlayAreaTouches` and
:class:`~numbergoup.ui_mobile.views.game_parts.controls.GameControls`, on what
:class:`~numbergoup.ui_mobile.views.game_parts.state.GameState` declares. This
class builds the screen, and has Pause and New game.
"""

from __future__ import annotations

from typing import Any

import flet as ft
from arcadekit.core import Control

from numbergoup.games.prizes.catalogue import has_prizes
from numbergoup.palette import skill_colour
from numbergoup.ui_mobile.arcade.board import Board
from numbergoup.ui_mobile.arcade.play import PhonePlay
from numbergoup.ui_mobile.arcade.shelf import PhoneSpec
from numbergoup.ui_mobile.views.game_parts.clock import GameClock
from numbergoup.ui_mobile.views.game_parts.controls import GameControls
from numbergoup.ui_mobile.views.game_parts.records import GameRecords
from numbergoup.ui_mobile.views.game_parts.touches import PlayAreaTouches
from numbergoup.ui_mobile.views.help import help_button
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.taproom import GAME_ICONS


class GameScreen(GameClock, GameRecords, PlayAreaTouches, GameControls):
    """One game, full screen; :meth:`start` sets its clock going, :meth:`stop` stops it."""

    def __init__(self, host: ScreenHost, spec: PhoneSpec[Any], seed: int | None = None) -> None:
        """Build the screen with a new game of ``spec``."""
        self.host = host
        self.spec = spec
        self.play = PhonePlay(spec, seed, self._remembered(), self._player())
        self.best = 0
        self.fastest = None
        self._running = False
        self._boxes = 0
        colours = host.colours
        cabinet = spec.cabinet
        self.score = ft.Text("0", size=22, weight=ft.FontWeight.W_700)
        self.record = ft.Text("0", size=22, weight=ft.FontWeight.W_700)
        self.time = ft.Text("0:00", size=22, weight=ft.FontWeight.W_700)
        self.fps = ft.Text("", size=10, color=colours.faint)
        self.pause_button = ft.OutlinedButton("Pause", on_click=lambda _e: self.toggle_pause())
        figures = ft.Row(
            [
                _figure(spec.counter, self.score, colours.muted),
                _figure("BEST", self.record, colours.muted),
                _figure("TIME", self.time, colours.muted),
            ],
            spacing=24,
        )
        self.board = Board(spec, host.colours, self._resized)
        board = self.board.control
        self.halves: list[ft.GestureDetector] = []
        self.touch: ft.Control
        if spec.halves:
            # Each half is its own detector, so two fingers can hold both flippers at once.
            self.halves = [self._holder(ft.Container(), Control.LEFT, expand=True),
                           self._holder(ft.Container(), Control.RIGHT, expand=True)]  # fmt: skip
            row = ft.Row(
                list[ft.Control](self.halves), spacing=0, left=0, top=0, right=0, bottom=0
            )
            self.touch = ft.Stack([board, row], expand=True)
        elif spec.zooms:
            self._pinch = 1.0  # the pinch's scale so far
            self.touch = ft.GestureDetector(
                content=board,
                expand=True,
                on_tap_up=self._tapped,  # (a tap, not the start of a press and hold)
                on_long_press_start=self._held,
                on_scale_start=self._pinched,  # (a scale gesture is a drag, too)
                on_scale_update=self._pinching,
            )
        else:
            self.touch = ft.GestureDetector(
                content=board,
                expand=True,
                on_tap_up=self._tapped,
                on_long_press_start=self._held,
            )
        self.game_buttons = ft.Row(
            [self._button(button) for button in spec.buttons],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=16,
        )
        title = ft.Row(
            [
                ft.Text(
                    f"{GAME_ICONS[cabinet]} {cabinet.label}", size=20, weight=ft.FontWeight.W_700
                ),
                ft.Text(f"{cabinet.stat.label} game", color=skill_colour(cabinet.stat, colours)),
            ],
            vertical_alignment=ft.CrossAxisAlignment.END,
        )
        # Only a game with prizes gets the button.
        self.prizes_button: ft.TextButton | None = None
        if has_prizes(cabinet):
            self.prizes_button = ft.TextButton("Prizes", on_click=lambda _e: self.show_prizes())
            title.controls.append(self.prizes_button)
            self._show_boxes()
        buttons = ft.Row(
            [
                self.pause_button,
                ft.FilledButton(spec.new_label, on_click=lambda _e: self.new_game()),
                help_button(host, f"How to play {cabinet.label}", spec.controls),
                self.fps,
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        )
        # Only a game with variants gets the buttons: Flet refuses an empty one, even hidden.
        self.variants: ft.SegmentedButton | None = None
        if spec.variants:
            self.variants = ft.SegmentedButton(
                segments=[
                    ft.Segment(value=key, label=ft.Text(name)) for key, name in spec.variants
                ],
                selected=[self.play.variant],
                show_selected_icon=False,
                on_change=lambda event: self.pick(str(event.control.selected[0])),
            )
        top = [title, self.variants] if self.variants is not None else [title]
        self.strip_width = 0.0
        self.strip: ft.GestureDetector | None = self._strip() if spec.slides else None
        self.pad: ft.Column | None = self._pad() if spec.pad else None
        under: list[ft.Control] = [part for part in (self.strip, self.pad) if part is not None]
        if spec.buttons:
            under.append(self.game_buttons)
        under.append(buttons)
        self.control = ft.Column(
            [*top, figures, self.touch, *under],
            expand=True,
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._read_best()

    # ----- Pause and New game -----

    def toggle_pause(self) -> None:
        """Pause, or carry on."""
        self.play.set_paused(not self.play.paused)
        self.redraw()

    def new_game(self, variant: str | None = None) -> None:
        """Start again on the same play area (at ``variant``, or the same one)."""
        old = self.play
        self.play = PhonePlay(
            self.spec,
            variant=old.variant if variant is None else variant,
            player=self._player(),
        )
        self.play.width, self.play.height = old.width, old.height
        self._read_best()
        self.redraw()


def _figure(caption: str, value: ft.Text, colour: str) -> ft.Control:
    return ft.Column([ft.Text(caption, size=10, color=colour), value], spacing=0)
