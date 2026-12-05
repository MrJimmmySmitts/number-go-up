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
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

import flet as ft
import flet.canvas as cv

from numbergoup.games.arcade.core import Control
from numbergoup.palette import skill_colour
from numbergoup.ui_mobile.arcade.board import Board
from numbergoup.ui_mobile.arcade.play import PhonePlay
from numbergoup.ui_mobile.arcade.shelf import PhoneSpec, TouchButton
from numbergoup.ui_mobile.views.help import help_button
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.arcade import clock_text, finished_text
from numbergoup.wording.taproom import GAME_ICONS

FRAME = 1 / 60  # seconds between frames, at best
STRIP = 64  # the slide strip's height, in pixels
ARROWS = (
    (Control.UP, ft.Icons.ARROW_UPWARD),
    (Control.LEFT, ft.Icons.ARROW_BACK),
    (Control.DOWN, ft.Icons.ARROW_DOWNWARD),
    (Control.RIGHT, ft.Icons.ARROW_FORWARD),
)


class GameScreen:
    """One game, full screen; :meth:`start` sets its clock going, :meth:`stop` stops it."""

    def __init__(self, host: ScreenHost, spec: PhoneSpec[Any], seed: int | None = None) -> None:
        """Build the screen with a new game of ``spec``."""
        self.host = host
        self.spec = spec
        self.play = PhonePlay(spec, seed, self._remembered())
        self.best = 0
        self.fastest: float | None = None  # the best time, for a game against the clock
        self._running = False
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

    # ----- the clock -----

    def start(self) -> None:
        """Set the game's clock going (the screen is up)."""
        if not self._running:
            self._running = True
            self.host.page.run_task(self._run)

    def stop(self) -> None:
        """Pause and stop the clock (the screen is going, or the app went to the background)."""
        self.play.set_paused(True)
        self._running = False

    async def _run(self) -> None:
        last = time.perf_counter()
        while self._running:
            # (Less the time the last frame took, so drawing doesn't slow the clock.)
            await asyncio.sleep(max(FRAME - (time.perf_counter() - last), 0.0))
            now = time.perf_counter()
            self.frame(now - last)
            last = now

    def frame(self, seconds: float) -> None:
        """Move the game on by ``seconds`` and redraw it; note it once it's over."""
        self.play.tick(seconds)
        if self.play.just_over:
            self._finished()
        self.redraw()

    def redraw(self) -> None:
        """Draw the game and its figures as they are now, sending the phone only what changed."""
        self.board.colours = self.host.colours
        changed = self.board.draw(self.play) + self._set_figures()
        for control in changed:
            with contextlib.suppress(RuntimeError):  # not on the page yet (it draws once it is)
                control.update()

    def _set_figures(self) -> list[ft.Control]:
        """Show the score, the record, the time, the frame rate and Pause; return what changed."""
        play, game = self.play, self.play.game
        changed: list[ft.Control] = []
        figures = (
            (self.score, f"{self.spec.shown(game):,}"),
            (self.record, self.record_text()),
            (self.time, clock_text(game.seconds)),
            (self.fps, f"{play.fps:.0f} fps" if play.fps else ""),
        )
        for text, value in figures:
            if text.value != value:
                text.value = value
                changed.append(text)
        pause = "Resume" if play.paused else "Pause"
        if self.pause_button.content != pause:
            self.pause_button.content = pause
            changed.append(self.pause_button)
        return changed

    # ----- buttons and touches -----

    def toggle_pause(self) -> None:
        """Pause, or carry on."""
        self.play.set_paused(not self.play.paused)
        self.redraw()

    def new_game(self, variant: str | None = None) -> None:
        """Start again on the same play area (at ``variant``, or the same one)."""
        old = self.play
        self.play = PhonePlay(self.spec, variant=old.variant if variant is None else variant)
        self.play.width, self.play.height = old.width, old.height
        self._read_best()
        self.redraw()

    def pick(self, variant: str) -> None:
        """Start a new game at ``variant`` (such as a difficulty), and remember it."""
        self.host.attempt(lambda: self.host.companion.set_variant(self.spec.cabinet, variant))
        if self.variants is not None:
            self.variants.selected = [variant]
        self.new_game(variant)

    def record_text(self) -> str:
        """Return the record to beat: the best score, or the fastest win (a dash before one)."""
        if self.spec.cabinet.timed:
            return clock_text(self.fastest) if self.fastest is not None else "–"
        return f"{max(self.best, self.play.game.score):,}"

    def _remembered(self) -> str:
        keys = [key for key, _name in self.spec.variants]
        found: list[str] = []
        companion = self.host.companion
        if keys and self.host.attempt(
            lambda: found.append(companion.variant(self.spec.cabinet, keys))
        ):
            return found[0]
        return keys[0] if keys else ""

    def _resized(self, event: cv.CanvasResizeEvent) -> None:
        self.play.width, self.play.height = float(event.width), float(event.height)
        self.redraw()

    def _pinched(self, _event: ft.ScaleStartEvent[Any]) -> None:
        self._pinch = 1.0

    def _pinching(self, event: ft.ScaleUpdateEvent[Any]) -> None:
        moved, focus = event.focal_point_delta, event.local_focal_point
        if moved is not None:
            self.play.pan(moved.x, moved.y)
        if event.pointer_count >= 2 and focus is not None and event.scale > 0:
            self.play.zoom(event.scale / self._pinch, focus.x, focus.y)
            self._pinch = event.scale
        # (The next frame draws it: touches can come faster than frames.)

    def _tapped(self, event: ft.TapEvent[Any]) -> None:
        if self.play.restarting:  # (and the tap plays on, setting the new game off)
            self.new_game()
        position = event.local_position
        if position is not None:
            self.play.tap(position.x, position.y)

    def _strip(self) -> ft.GestureDetector:
        """Return the strip under the play area that a finger slides along to steer."""
        colours = self.host.colours
        sized = cv.Canvas(left=0, top=0, right=0, bottom=0, on_resize=self._strip_sized)
        words = ft.Container(
            ft.Text("Slide here", size=12, color=colours.muted),
            alignment=ft.Alignment.CENTER,
            left=0,
            top=0,
            right=0,
            bottom=0,
        )
        face = ft.Container(
            ft.Stack([sized, words]),
            height=STRIP,
            bgcolor=colours.raised,
            border=ft.Border.all(1, colours.border),
            border_radius=12,
        )
        return ft.GestureDetector(
            content=face,
            on_pan_down=lambda event: self._slid(event.local_position),
            on_pan_update=lambda event: self._slid(event.local_position),
            on_tap_up=self._strip_tapped,
        )

    def _strip_sized(self, event: cv.CanvasResizeEvent) -> None:
        self.strip_width = float(event.width)

    def _along(self, position: Any) -> float | None:
        if position is None or self.strip_width <= 0:
            return None
        return float(position.x) / self.strip_width

    def _slid(self, position: Any) -> None:
        fraction = self._along(position)
        if fraction is not None:
            self.play.slide(fraction)

    def _strip_tapped(self, event: ft.TapEvent[Any]) -> None:
        if self.play.restarting:
            self.new_game()
        fraction = self._along(event.local_position)
        if fraction is not None:
            self.play.slide_tap(fraction)

    def _pad(self) -> ft.Column:
        """Return the four arrows under the play area, each pressed while a finger is on it."""
        colours = self.host.colours
        keys = {}
        for control, icon in ARROWS:
            face = ft.Container(
                ft.Icon(icon, color=colours.on_primary),
                width=72,
                height=52,
                border_radius=14,
                alignment=ft.Alignment.CENTER,
            )
            keys[control] = self._holder(face, control)
            face.bgcolor = colours.primary
        middle = ft.MainAxisAlignment.CENTER
        return ft.Column(
            [
                ft.Row([keys[Control.UP]], alignment=middle),
                ft.Row(
                    [keys[Control.LEFT], keys[Control.DOWN], keys[Control.RIGHT]],
                    alignment=middle,
                    spacing=10,
                ),
            ],
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _holder(
        self, content: ft.Container, control: Control, *, expand: bool = False
    ) -> ft.GestureDetector:
        """Return ``content`` made to hold ``control`` while a finger is on it (even sliding)."""
        content.bgcolor = ft.Colors.TRANSPARENT  # (an empty box would let touches through)
        content.expand = expand
        return ft.GestureDetector(
            content=content,
            expand=expand,
            on_pan_down=lambda _e: self.play.press(control),
            on_pan_end=lambda _e: self.play.release(control),
            on_pan_cancel=lambda _e: self.play.release(control),
        )

    def _button(self, button: TouchButton) -> ft.Control:
        colours = self.host.colours
        if not button.hold:
            return ft.FilledTonalButton(
                button.label, on_click=lambda _e: self.play.tap_control(button.control)
            )
        face = ft.Container(
            ft.Text(button.label, color=colours.on_primary, weight=ft.FontWeight.W_600),
            padding=ft.Padding.symmetric(horizontal=28, vertical=12),
            border_radius=20,
        )
        held = self._holder(face, button.control)
        face.bgcolor = colours.primary  # (a held button shows; the halves stay clear)
        return held

    def _held(self, event: ft.LongPressStartEvent[Any]) -> None:
        position = event.local_position
        if position is not None:
            self.play.hold(position.x, position.y)

    # ----- records -----

    def _read_best(self) -> None:
        scores: list[Any] = []
        if self.host.attempt(lambda: scores.append(self.host.companion.scores())):
            self.best = scores[0].best(self.spec.cabinet, self.play.variant)
            self.fastest = scores[0].fastest(self.spec.cabinet, self.play.variant)

    def _finished(self) -> None:
        game, variant = self.play.game, self.play.variant
        done: list[Any] = []
        finish = self.host.companion.finish_game
        if self.host.attempt(
            lambda: done.append(
                finish(self.spec.cabinet, game.score, variant, game.seconds, won=game.won)
            )
        ):
            self.host.toast(finished_text(done[0]))
            self.best = max(self.best, game.score)
            if game.won and (self.fastest is None or game.seconds < self.fastest):
                self.fastest = game.seconds


def _figure(caption: str, value: ft.Text, colour: str) -> ft.Control:
    return ft.Column([ft.Text(caption, size=10, color=colour), value], spacing=0)
