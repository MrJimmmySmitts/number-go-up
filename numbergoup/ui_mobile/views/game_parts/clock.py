"""A phone game's clock: the frame loop, and redrawing only what changed.

:class:`GameClock` is the part of the game screen that, while it's up, moves
the game on by the time between frames (about 60 a second, fewer if the phone
can't keep up) on the page's event loop, and redraws it: the play area's
canvases and the figures over it, each only if it changed, so a still frame
sends the phone nothing.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import TYPE_CHECKING

from numbergoup.ui_mobile.views.game_parts.state import GameState
from numbergoup.wording.arcade import clock_text

if TYPE_CHECKING:
    import flet as ft

FRAME = 1 / 60  # seconds between frames, at best


class GameClock(GameState):
    """A game screen's clock and redrawing (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def _finished(self) -> None:
            """Note the finished game (``records``)."""

        def _note_boxes(self) -> None:
            """Note the prize boxes earned (``records``)."""

        def record_text(self) -> str:
            """The record to beat (``records``)."""
            raise NotImplementedError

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
        self._note_boxes()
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
