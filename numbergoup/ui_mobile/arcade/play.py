"""A game being played on the phone: its clock, pausing, touches and notes (no Flet).

:class:`PhonePlay` is the phone's game view without the drawing: the screen
gives it the time between frames and the touches it sees, draws what it
holds, and reports the game once it's over. Keeping this free of Flet lets
the desktop's tests play a phone game.
"""

from __future__ import annotations

import secrets
from typing import Any

from arcadekit.core import ArcadeGame, Control, Phase, Stepper
from sketchkit.camera import Camera
from sketchkit.fit import Fit

from numbergoup.games.arcade.player import Player
from numbergoup.ui_mobile.arcade.shelf import PhoneSpec

MARGIN = 8.0  # pixels round the play area
PAUSED = "Paused · tap Resume"
OVER = "Game over · tap New game"
OVER_TAP = "Game over · tap to play again"
ZOOM_IN = "Zoom in to play"
EDGE = 0.06  # how much of each end of the strip holds the paddle against the wall
FPS_EVERY = 1.0  # seconds between frame-rate readings


def along(fraction: float) -> float:
    """Return how far across the play area a finger ``fraction`` along the strip puts the paddle.

    The ends of the strip hold it against the walls, so they're easy to reach.
    """
    return min(max((fraction - EDGE) / (1 - 2 * EDGE), 0.0), 1.0)


class PhonePlay:
    """One game of ``spec``, moved on by the screen's frames."""

    def __init__(
        self,
        spec: PhoneSpec[Any],
        seed: int | None = None,
        variant: str = "",
        player: Player | None = None,
    ) -> None:
        """Start a game of ``spec`` for ``player`` (from ``seed``, or a random one)."""
        self.spec = spec
        self.variant = variant
        self.game: ArcadeGame = spec.make(
            secrets.randbelow(2**31) if seed is None else seed, variant, player or Player()
        )
        self.paused = False
        self.reported = False
        self.camera = Camera(self.game.width, self.game.height) if spec.zooms else None
        self.width = 0.0  # the play area's size, in pixels (the screen sets it)
        self.height = 0.0
        self.fps = 0.0  # frames drawn a second, lately
        self._stepper = Stepper()
        self._frames = 0
        self._counting = 0.0

    # ----- the clock -----

    def tick(self, seconds: float) -> bool:
        """Move the game on by ``seconds``; return whether it changed."""
        self._count(seconds)
        if self.paused:
            return False
        steps = self._stepper.advance(seconds)
        for _ in range(steps):
            self.game.step()
        return steps > 0

    def _count(self, seconds: float) -> None:
        self._frames += 1
        self._counting += seconds
        if self._counting >= FPS_EVERY:
            self.fps = self._frames / self._counting
            self._frames, self._counting = 0, 0.0

    @property
    def just_over(self) -> bool:
        """Return whether the game is over and not yet reported (then note it's reported)."""
        if self.game.over and not self.reported:
            self.reported = True
            return True
        return False

    def set_paused(self, on: bool) -> None:
        """Pause play (letting every control go), or carry on."""
        if on == self.paused or (on and self.game.phase is not Phase.PLAYING):
            return
        self.paused = on
        if on:
            self.game.let_go()
        self._stepper.reset()

    @property
    def hidden(self) -> bool:
        """Return whether the play is hidden (paused against the clock: no free thinking time)."""
        return self.paused and self.spec.cabinet.timed

    def note(self) -> str:
        """Return what's written over the game: how to start, paused, or over."""
        if self.game.over:
            if not self.spec.over_banner:
                return ""
            return OVER_TAP if self.spec.restarts else OVER
        if self.paused:
            return PAUSED
        if self.camera is not None and not self.camera.tappable:
            return ZOOM_IN
        if self.spec.waiting(self.game):
            return self.spec.ready
        return ""

    # ----- touches -----

    def fit(self) -> Fit:
        """Return how the game's units sit on the play area (zoomed and moved, if it zooms)."""
        width, height = max(self.width, 1.0), max(self.height, 1.0)
        if self.camera is not None:
            return self.camera.fit(width, height)
        return Fit.of(self.game.width, self.game.height, width, height, MARGIN)

    def tap(self, x: float, y: float) -> None:
        """Pass on a tap at the pixel (``x``, ``y``) (the second button, if taps flag)."""
        self._point(x, y, alt=self.spec.tap_flags)

    def hold(self, x: float, y: float) -> None:
        """Pass on a press and hold at the pixel (``x``, ``y``): the first button, if taps flag."""
        if self.spec.tap_flags:
            self._point(x, y, alt=False)

    def _point(self, x: float, y: float, *, alt: bool) -> None:
        if self.paused or not self.spec.taps:
            return
        if self.camera is not None and not self.camera.tappable:
            return  # (too small to tap the right square)
        at = self.fit().to_game(x, y)
        self.game.point(at.x, at.y, alt=alt)

    def pan(self, dx: float, dy: float) -> None:
        """Move the view ``dx``, ``dy`` pixels (a finger dragging the game), if it zooms."""
        if self.camera is not None:
            self.fit()  # (so the camera knows the play area)
            self.camera.pan(dx, dy)

    def zoom(self, factor: float, x: float, y: float) -> None:
        """Zoom by ``factor`` round the pixel (``x``, ``y``) (fingers pinching), if it zooms."""
        if self.camera is not None:
            self.fit()
            self.camera.zoom(factor, x, y)

    def press(self, control: Control) -> None:
        """Hold ``control`` down (a finger on a half of the table, or on a button)."""
        if not self.paused:
            self.game.press(control)

    def release(self, control: Control) -> None:
        """Let ``control`` go (the finger lifted)."""
        self.game.release(control)

    def tap_control(self, control: Control) -> None:
        """Press and let go of ``control`` at once (a tapped button)."""
        self.press(control)
        self.release(control)

    @property
    def restarting(self) -> bool:
        """Return whether a tap on the play area now should start a new game (it's over)."""
        return self.spec.restarts and self.game.over

    def slide(self, fraction: float) -> None:
        """Follow a finger ``fraction`` of the way along the strip (moving the paddle)."""
        if self.paused or not self.spec.slides:
            return
        self.game.aim(along(fraction) * self.game.width, self.game.height)

    def slide_tap(self, fraction: float) -> None:
        """Pass on a tap ``fraction`` of the way along the strip (a click there: a serve)."""
        if self.paused or not self.spec.slides:
            return
        self.game.point(along(fraction) * self.game.width, self.game.height)
