"""A game on the phone: its figures, the play area, Pause and New game, and how to play.

The play area is a canvas inside a gesture detector. While the screen is up, a
loop on the page's event loop moves the game on by the time between frames
(about 60 a second, fewer if the phone can't keep up) and redraws it with the
shared drawing (:mod:`numbergoup.drawing`). A finished game is noted, and
syncs like everything else. The frames drawn a second show faintly, to see
how the phone keeps up.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

import flet as ft
import flet.canvas as cv

from numbergoup.palette import skill_colour
from numbergoup.ui_mobile.arcade.canvas import CanvasSketch
from numbergoup.ui_mobile.arcade.play import PhonePlay
from numbergoup.ui_mobile.arcade.shelf import PhoneSpec
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.arcade import clock_text, finished_text
from numbergoup.wording.taproom import GAME_ICONS

FRAME = 1 / 60  # seconds between frames, at best


class GameScreen:
    """One game, full screen; :meth:`start` sets its clock going, :meth:`stop` stops it."""

    def __init__(self, host: ScreenHost, spec: PhoneSpec[Any], seed: int | None = None) -> None:
        """Build the screen with a new game of ``spec``."""
        self.host = host
        self.spec = spec
        self.play = PhonePlay(spec, seed)
        self.best = 0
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
        self.canvas = cv.Canvas(expand=True, on_resize=self._resized)
        self.touch = ft.GestureDetector(
            content=ft.Container(self.canvas, expand=True),
            expand=True,
            on_tap_down=self._tapped,
            on_pan_update=self._dragged,
            on_pan_end=lambda _e: self.play.lift(),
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
                ft.FilledButton("New game", on_click=lambda _e: self.new_game()),
                self.fps,
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        )
        self.controls = ft.Text(spec.controls, size=12, color=colours.muted)
        self.control = ft.Column(
            [title, figures, self.touch, buttons, self.controls],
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
            await asyncio.sleep(FRAME)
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
        """Draw the game and its figures as they are now."""
        play, game = self.play, self.play.game
        sketch = CanvasSketch(play.fit(), self.host.colours)
        if play.hidden:
            sketch.frame(0, 0, game.width, game.height)
        else:
            self.spec.draw(sketch, game)
        note = play.note()
        if note:
            sketch.banner(note, game.width, self.spec.banner_at)
        self.canvas.shapes = sketch.shapes
        self.score.value = f"{self.spec.shown(game):,}"
        self.record.value = f"{max(self.best, game.score):,}"
        self.time.value = clock_text(game.seconds)
        self.fps.value = f"{play.fps:.0f} fps" if play.fps else ""
        self.pause_button.content = "Resume" if play.paused else "Pause"
        with contextlib.suppress(RuntimeError):  # not on the page yet (it draws once it is)
            self.control.update()

    # ----- buttons and touches -----

    def toggle_pause(self) -> None:
        """Pause, or carry on."""
        self.play.set_paused(not self.play.paused)
        self.redraw()

    def new_game(self) -> None:
        """Start again (on the same play area)."""
        old = self.play
        self.play = PhonePlay(self.spec, variant=old.variant)
        self.play.width, self.play.height = old.width, old.height
        self._read_best()
        self.redraw()

    def _resized(self, event: cv.CanvasResizeEvent) -> None:
        self.play.width, self.play.height = float(event.width), float(event.height)
        self.redraw()

    def _tapped(self, event: ft.TapEvent[Any]) -> None:
        position = event.local_position
        if position is not None:
            self.play.tap(position.x, position.y)

    def _dragged(self, event: ft.DragUpdateEvent[Any]) -> None:
        delta = event.local_delta
        if delta is not None:
            self.play.drag(delta.x, delta.y)

    # ----- records -----

    def _read_best(self) -> None:
        scores: list[Any] = []
        if self.host.attempt(lambda: scores.append(self.host.companion.scores())):
            self.best = scores[0].best(self.spec.cabinet, self.play.variant)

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


def _figure(caption: str, value: ft.Text, colour: str) -> ft.Control:
    return ft.Column([ft.Text(caption, size=10, color=colour), value], spacing=0)
