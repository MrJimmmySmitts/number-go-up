"""A game's rules, moving on in fixed steps (no toolkit).

Every game is a subclass of :class:`ArcadeGame`. Time only moves on in whole
steps of :data:`STEP` seconds, each made by :meth:`ArcadeGame.step`, so a game
plays the same on a fast computer and a slow one. Its randomness comes from
:attr:`ArcadeGame.random`, seeded when it's made, and every input is noted with
the step it arrived on (:attr:`ArcadeGame.inputs`). So :func:`replay` can play a
game again exactly: tests use that, and so could a bug report.

The UI holds the clock: a :class:`Stepper` turns the real time between frames
into the number of steps to make, keeping the remainder for the next frame.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum
from typing import TypeVar

STEPS_A_SECOND = 120
STEP = 1 / STEPS_A_SECOND
MOST_STEPS = STEPS_A_SECOND // 4
"""The most steps one frame makes: after a long stall the game skips ahead, not races."""


class Control(Enum):
    """A button the player holds or taps; the UI maps keys onto these."""

    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"
    ACTION = "action"  # the main button: launch, flip, reveal
    ALT = "alt"  # the second button: flag, the other flipper


class Phase(Enum):
    """Where a game is: waiting for the first move, being played, or over."""

    READY = "ready"
    PLAYING = "playing"
    OVER = "over"


@dataclass(frozen=True)
class Input:
    """One input, and the step it arrived on.

    ``kind`` is ``press``, ``release``, ``point`` or ``aim``. For a press or
    release, ``control`` says which; a ``point`` (a click, in the game's own
    units) has ``x``, ``y`` and ``alt`` (the second mouse button); an ``aim``
    (the mouse moving, for games steered by it) has ``x`` and ``y``.
    """

    tick: int
    kind: str
    control: Control | None = None
    x: float = 0.0
    y: float = 0.0
    alt: bool = False


class ArcadeGame:
    """The rules of one game, played from :attr:`seed`.

    Subclasses set :attr:`width` and :attr:`height` (the play area, in the
    game's own units, which the UI scales to fit) and override :meth:`update`,
    and :meth:`pressed` or :meth:`pointed` for inputs that act at once. A game
    starts :attr:`~Phase.READY` and only moves on once something calls
    :meth:`start` (usually the player's first move), until :meth:`end`.
    """

    width: float = 100.0
    height: float = 100.0

    def __init__(self, seed: int) -> None:
        """Start a game whose randomness comes from ``seed``."""
        self.seed = seed
        self.random = random.Random(seed)  # noqa: S311 - a game, not a secret: replays need the seed
        self.ticks = 0
        self.score = 0
        self.won = False  # set by a game that can be won, before it ends
        self.phase = Phase.READY
        self.inputs: list[Input] = []
        self._held: set[Control] = set()

    @property
    def over(self) -> bool:
        """Return whether the game has ended."""
        return self.phase is Phase.OVER

    @property
    def seconds(self) -> float:
        """Return how long it has been played (steps, as seconds)."""
        return self.ticks * STEP

    def held(self, control: Control) -> bool:
        """Return whether ``control`` is held down."""
        return control in self._held

    def press(self, control: Control) -> None:
        """Hold ``control`` down (a repeat while it's held is ignored)."""
        if self.over or control in self._held:
            return
        self._held.add(control)
        self.inputs.append(Input(self.ticks, "press", control))
        self.pressed(control)

    def release(self, control: Control) -> None:
        """Let ``control`` go."""
        if control not in self._held:
            return
        self._held.discard(control)
        self.inputs.append(Input(self.ticks, "release", control))
        self.released(control)

    def point(self, x: float, y: float, *, alt: bool = False) -> None:
        """Click at (``x``, ``y``) in the game's units; ``alt`` for the second button."""
        if self.over:
            return
        self.inputs.append(Input(self.ticks, "point", x=x, y=y, alt=alt))
        self.pointed(x, y, alt=alt)

    def aim(self, x: float, y: float) -> None:
        """Note the mouse moving to (``x``, ``y``), in the game's units."""
        if self.over:
            return
        self.inputs.append(Input(self.ticks, "aim", x=x, y=y))
        self.aimed(x, y)

    def step(self) -> None:
        """Move the game on by one step, if it's being played (time stands still otherwise)."""
        if self.phase is not Phase.PLAYING:
            return
        self.ticks += 1
        self.update()

    def start(self) -> None:
        """Start play, if it's waiting for the first move."""
        if self.phase is Phase.READY:
            self.phase = Phase.PLAYING

    def let_go(self) -> None:
        """Let every held control go (when play is paused, keys let go unseen)."""
        for control in list(Control):
            self.release(control)

    def end(self) -> None:
        """End the game (it can't be played on)."""
        self.phase = Phase.OVER
        self._held.clear()

    # ----- for subclasses -----

    def update(self) -> None:
        """Make one step of the game's rules."""

    def pressed(self, control: Control) -> None:
        """React at once to ``control`` being pressed."""

    def released(self, control: Control) -> None:
        """React at once to ``control`` being let go."""

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """React to a click at (``x``, ``y``)."""

    def aimed(self, x: float, y: float) -> None:
        """React to the mouse moving to (``x``, ``y``) (most games ignore it)."""


G = TypeVar("G", bound=ArcadeGame)


def replay(make: Callable[[int], G], seed: int, inputs: Iterable[Input], ticks: int) -> G:
    """Play a new game from ``seed`` with ``inputs`` for ``ticks`` steps; return it.

    A game played live and its replay end up the same, step for step.
    """
    game = make(seed)
    pending = sorted(inputs, key=lambda i: i.tick)
    index = 0
    for tick in range(ticks + 1):
        while index < len(pending) and pending[index].tick == tick:
            _apply(game, pending[index])
            index += 1
        if tick < ticks:
            game.step()
    return game


def _apply(game: ArcadeGame, entry: Input) -> None:
    if entry.kind == "point":
        game.point(entry.x, entry.y, alt=entry.alt)
    elif entry.kind == "aim":
        game.aim(entry.x, entry.y)
    elif entry.control is not None and entry.kind == "press":
        game.press(entry.control)
    elif entry.control is not None:
        game.release(entry.control)


class Stepper:
    """Turns real time into whole steps, keeping what's left over for next time."""

    def __init__(self, step: float = STEP, most: int = MOST_STEPS) -> None:
        """Make steps of ``step`` seconds, at most ``most`` at a time."""
        self.step = step
        self.most = most
        self._left = 0.0

    def advance(self, seconds: float) -> int:
        """Add ``seconds`` of real time; return how many steps to make now."""
        self._left += max(seconds, 0.0)
        steps = int(self._left / self.step)
        self._left -= steps * self.step
        if steps > self.most:
            steps, self._left = self.most, 0.0  # a stall: skip ahead
        return steps

    @property
    def between(self) -> float:
        """Return how far it is to the next step, 0 to 1 (for smooth drawing)."""
        return self._left / self.step

    def reset(self) -> None:
        """Forget any time left over (after a pause)."""
        self._left = 0.0
