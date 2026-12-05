"""A game being played on the phone: its clock, pausing, touches and notes (no Flet).

:class:`PhonePlay` is the phone's game view without the drawing: the screen
gives it the time between frames and the touches it sees, draws what it
holds, and reports the game once it's over. Keeping this free of Flet lets
the desktop's tests play a phone game.
"""

from __future__ import annotations

import secrets
from typing import Any

from numbergoup.drawing.fit import Fit
from numbergoup.games.arcade.core import ArcadeGame, Control, Phase, Stepper
from numbergoup.ui_mobile.arcade.shelf import PhoneSpec

SWIPE = 28.0  # pixels a finger moves before it counts as a swipe
MARGIN = 8.0  # pixels round the play area
PAUSED = "Paused · tap Resume"
OVER = "Game over · tap New game"
FPS_EVERY = 1.0  # seconds between frame-rate readings


def swipe_control(dx: float, dy: float, least: float = SWIPE) -> Control | None:
    """Return the arrow a finger's move points along, once it's moved ``least`` pixels."""
    if max(abs(dx), abs(dy)) < least:
        return None
    if abs(dx) > abs(dy):
        return Control.RIGHT if dx > 0 else Control.LEFT
    return Control.DOWN if dy > 0 else Control.UP


class PhonePlay:
    """One game of ``spec``, moved on by the screen's frames."""

    def __init__(self, spec: PhoneSpec[Any], seed: int | None = None, variant: str = "") -> None:
        """Start a game of ``spec`` (from ``seed``, or a random one)."""
        self.spec = spec
        self.variant = variant
        self.game: ArcadeGame = spec.make(
            secrets.randbelow(2**31) if seed is None else seed, variant
        )
        self.paused = False
        self.reported = False
        self.flagging = False  # Flag mode: taps flag instead of uncovering
        self.width = 0.0  # the play area's size, in pixels (the screen sets it)
        self.height = 0.0
        self.fps = 0.0  # frames drawn a second, lately
        self._stepper = Stepper()
        self._dragged = (0.0, 0.0)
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
            return OVER if self.spec.over_banner else ""
        if self.paused:
            return PAUSED
        if self.spec.waiting(self.game):
            return self.spec.ready
        return ""

    # ----- touches -----

    @property
    def turned(self) -> bool:
        """Return whether the game is drawn on its side (it's wider than tall, and may turn)."""
        return self.spec.turns and self.game.width > self.game.height

    @property
    def shown_width(self) -> float:
        """Return how many units across the game is drawn (its height, if it's turned)."""
        return self.game.height if self.turned else self.game.width

    def fit(self) -> Fit:
        """Return how the game's units, as drawn, sit on the play area."""
        width, height = max(self.width, 1.0), max(self.height, 1.0)
        game = self.game
        across, down = (game.height, game.width) if self.turned else (game.width, game.height)
        return Fit.of(across, down, width, height, MARGIN)

    def tap(self, x: float, y: float) -> None:
        """Pass on a tap at the pixel (``x``, ``y``) (a flag, in Flag mode)."""
        self._point(x, y, alt=self.flagging)

    def hold(self, x: float, y: float) -> None:
        """Pass on a press and hold at the pixel (``x``, ``y``): the second button (a flag)."""
        if self.spec.flags:
            self._point(x, y, alt=True)

    def _point(self, x: float, y: float, *, alt: bool) -> None:
        if self.paused or not self.spec.taps:
            return
        across, down = self._in_game(x, y)
        self.game.point(across, down, alt=alt)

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

    def steer(self, x: float, y: float) -> None:
        """Follow a finger at the pixel (``x``, ``y``), for a game steered by it (the paddle)."""
        if self.paused or not self.spec.steers:
            return
        self.game.aim(*self._in_game(x, y))

    def _in_game(self, x: float, y: float) -> tuple[float, float]:
        at = self.fit().to_game(x, y)
        return (at.y, at.x) if self.turned else (at.x, at.y)

    def drag(self, dx: float, dy: float) -> None:
        """Follow a finger moving (``dx``, ``dy``) pixels: each swipe it makes presses an arrow."""
        if self.paused or not self.spec.swipes:
            return
        moved_x, moved_y = self._dragged[0] + dx, self._dragged[1] + dy
        control = swipe_control(moved_x, moved_y)
        if control is None:
            self._dragged = (moved_x, moved_y)
            return
        self._dragged = (0.0, 0.0)  # (a long drag can make several turns)
        self.game.press(control)
        self.game.release(control)

    def lift(self) -> None:
        """The finger came off: a new swipe starts from nothing."""
        self._dragged = (0.0, 0.0)
