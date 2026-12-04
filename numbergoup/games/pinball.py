"""Pinball, Spirit's game: one simple table of our own (no toolkit).

Inspired by the space pinball of the Minesweeper era, but not a copy: a tall
table with a plunger lane down the right, three pop bumpers at the top, a bank
of three targets on the left, two slingshots above the flippers, and a drain
between them. Three balls; the score is all there is.

* **The plunger:** hold it (down or Enter) to pull it back further the longer
  it's held, up to a second, and let go to launch. A weak launch rolls back
  down the lane to try again. A one-way gate at the top of the lane keeps the
  ball on the table once it's out.
* **Flippers** swing up fast while held and fall back when let go; the ball
  picks up their motion where it meets them (:mod:`~numbergoup.games.arcade.flipper`).
* **Bumpers** (100) kick the ball away; **slingshots** (10) kick it across.
  **Targets** (500 each) light up; lighting all three scores 5,000 and raises
  the multiplier (up to 5x) for the rest of that ball.
* **Nudging** (up) jolts the ball, but nudge too often and the table **tilts**:
  the flippers die and nothing scores until that ball drains.
* Gravity pulls the ball down the table; it's a little stronger than on a real
  table, to keep things lively.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

from numbergoup.games.arcade.collide import Ball, Box, Hit, Post, Solid, Wall, pieces, push_out
from numbergoup.games.arcade.core import STEP, ArcadeGame, Control
from numbergoup.games.arcade.flipper import Flipper
from numbergoup.games.arcade.vector import Vec

WIDTH = 20.0
HEIGHT = 36.0
BALL_RADIUS = 0.5
GRAVITY = 50.0  # units a second, each second
FASTEST = 120.0  # the ball's top speed, units a second
WALL_BOUNCE = 0.6

LANE_X = 18.5  # the plunger lane's inner wall
LANE_TOP = 9.0
LANE_FLOOR = 34.5  # the plunger's face
REST = Vec((LANE_X + WIDTH) / 2, LANE_FLOOR - BALL_RADIUS)
PULL_SECONDS = 1.0
PULL_DEPTH = 1.5  # how far the plunger draws back, for drawing
LAUNCH_SLOWEST = 20.0
LAUNCH_FASTEST = 70.0
SETTLED = 3.0  # a ball slower than this on the plunger has rolled back to it
GATE = Wall(Vec(LANE_X, LANE_TOP), Vec(WIDTH, LANE_TOP - 1.2), tag="gate", bounce=WALL_BOUNCE)

MIDDLE = LANE_X / 2
FLIPPER_Y = 30.5
FLIPPER_SPREAD = 4.2  # from the middle to each pivot
FLIPPER_LENGTH = 3.2
FLIPPER_RADIUS = 0.35
FLIPPER_REST = math.radians(30)
FLIPPER_UP = math.radians(-28)
FLIPPER_SWING = 25.0  # radians a second
FLIPPER_FALL = 12.0

BUMPERS = (Vec(6.2, 9.5), Vec(12.3, 9.5), Vec(MIDDLE, 13.0))
BUMPER_RADIUS = 1.2
BUMPER_KICK = 30.0  # the least speed a bumper sends the ball off at
SLING_KICK = 26.0
SLING_FIRES = 3.0  # the least bounce that fires a slingshot (not a ball rolling down it)
TARGET_TOPS = (13.0, 15.0, 17.0)
TARGET_SIZE = (0.6, 1.4)
FLASH = 0.12  # seconds a bumper stays lit after a hit

BUMPER_POINTS = 100
SLING_POINTS = 10
TARGET_POINTS = 500
RELIT_POINTS = 50
BANK_POINTS = 5000
MOST_MULTIPLIER = 5

BALLS = 3
NUDGE_UP = 8.0  # units a second
NUDGE_SIDEWAYS = 3.0
TILT_AT = 3.0  # nudges in quick succession
WARN_AT = 2.0
COOL_SECONDS = 2.0  # how long each nudge counts towards a tilt


def arc(centre: Vec, radius: float, start: float, end: float, count: int = 8) -> list[Wall]:
    """Return walls following a circle from angle ``start`` to ``end`` (degrees, y down)."""
    points = [
        centre + Vec(math.cos(a), math.sin(a)) * radius
        for a in (math.radians(start + (end - start) * i / count) for i in range(count + 1))
    ]
    return [Wall(a, b, bounce=WALL_BOUNCE) for a, b in itertools.pairwise(points)]


def _mirror(point: Vec) -> Vec:
    return Vec(LANE_X - point.x, point.y)


LEFT_SLING = (Vec(2.0, 21.5), Vec(2.0, 25.0), Vec(4.0, 26.6))  # top, bottom, inner corner
RIGHT_SLING = tuple(_mirror(p) for p in LEFT_SLING)


def _sling(top: Vec, bottom: Vec, inner: Vec) -> list[Wall]:
    return [
        Wall(top, inner, tag="sling", bounce=WALL_BOUNCE),  # the kicking face
        Wall(top, bottom, bounce=WALL_BOUNCE),
        Wall(bottom, inner, bounce=WALL_BOUNCE),
    ]


def _pivot(side: int) -> Vec:
    return Vec(MIDDLE - side * FLIPPER_SPREAD, FLIPPER_Y)


def target_box(index: int) -> Box:
    """Return target ``index``'s box, on the left wall."""
    width, height = TARGET_SIZE
    top = TARGET_TOPS[index]
    return Box(0.0, top, width, top + height, tag=f"target{index}", bounce=WALL_BOUNCE)


def _table() -> tuple[Solid, ...]:
    walls: list[Solid] = [
        Wall(Vec(0, 26), Vec(0, 5), bounce=WALL_BOUNCE),
        *arc(Vec(5, 5), 5, 180, 270),
        Wall(Vec(5, 0), Vec(15, 0), bounce=WALL_BOUNCE),
        *arc(Vec(15, 5), 5, 270, 360),
        Wall(Vec(WIDTH, 5), Vec(WIDTH, HEIGHT), bounce=WALL_BOUNCE),
        Wall(Vec(LANE_X, LANE_TOP), Vec(LANE_X, HEIGHT), bounce=WALL_BOUNCE),
        Wall(Vec(LANE_X, LANE_FLOOR), Vec(WIDTH, LANE_FLOOR), tag="plunger", bounce=0.3),
        Wall(Vec(0, 26), _pivot(1), bounce=WALL_BOUNCE),  # the slopes down to the flippers
        Wall(Vec(LANE_X, 26), _pivot(-1), bounce=WALL_BOUNCE),
        *_sling(*LEFT_SLING),
        *_sling(*RIGHT_SLING),
    ]
    walls += [Post(centre, BUMPER_RADIUS, tag=f"bumper{i}") for i, centre in enumerate(BUMPERS)]
    walls += [target_box(i) for i in range(len(TARGET_TOPS))]
    return tuple(walls)


TABLE = _table()


def _flipper(side: int) -> Flipper:
    return Flipper(
        pivot=_pivot(side),
        length=FLIPPER_LENGTH,
        radius=FLIPPER_RADIUS,
        side=side,
        rest=FLIPPER_REST,
        up=FLIPPER_UP,
        swing=FLIPPER_SWING,
        fall=FLIPPER_FALL,
    )


@dataclass(frozen=True)
class Drained:
    """A ball that went down the drain, and when."""

    tick: int


class Pinball(ArcadeGame):
    """One game of Pinball."""

    width = WIDTH
    height = HEIGHT

    def __init__(self, seed: int) -> None:
        """Start a game: the first ball on the plunger."""
        super().__init__(seed)
        self.left = _flipper(1)
        self.right = _flipper(-1)
        self.ball = Ball(REST, Vec(), BALL_RADIUS)
        self.balls = BALLS  # left, counting the one in play
        self.serving = True
        self.pull = 0.0  # how far the plunger is drawn back, 0 to 1
        self.lit: set[int] = set()  # targets lit
        self.multiplier = 1
        self.danger = 0.0  # recent nudges, cooling
        self.tilted = False
        self.bumped: dict[int, int] = {}  # bumper: the tick it was last hit
        self.drained: Drained | None = None

    @property
    def flippers(self) -> tuple[Flipper, Flipper]:
        """Return the left and right flippers."""
        return self.left, self.right

    @property
    def warned(self) -> bool:
        """Return whether one more nudge soon would tilt the table."""
        return not self.tilted and self.danger >= WARN_AT - 1e-9

    def lit_bumper(self, index: int) -> bool:
        """Return whether bumper ``index`` was hit a moment ago."""
        hit = self.bumped.get(index)
        return hit is not None and (self.ticks - hit) * STEP < FLASH

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Flip, pull the plunger, or nudge."""
        self.start()
        if control is Control.LEFT and not self.tilted:
            self.left.held = True
        elif control is Control.RIGHT and not self.tilted:
            self.right.held = True
        elif control is Control.UP:
            self.nudge()

    def released(self, control: Control) -> None:
        """Let a flipper fall, or let the plunger go."""
        if control is Control.LEFT:
            self.left.held = False
        elif control is Control.RIGHT:
            self.right.held = False
        elif control is Control.ACTION:
            self.launch()

    def launch(self) -> None:
        """Send the ball up the lane, as hard as the plunger was pulled."""
        if not self.serving or self.pull <= 0:
            return
        speed = LAUNCH_SLOWEST + self.pull * (LAUNCH_FASTEST - LAUNCH_SLOWEST)
        self.serving = False
        self.pull = 0.0
        self.ball.position = REST
        self.ball.velocity = Vec(0, -speed * STEP)

    def nudge(self) -> None:
        """Jolt the ball (if it's in play); too many nudges at once tilt the table."""
        if self.serving or self.tilted or self.over:
            return
        sideways = self.random.uniform(-NUDGE_SIDEWAYS, NUDGE_SIDEWAYS)
        self.ball.velocity += Vec(sideways, -NUDGE_UP) * STEP
        self.danger += 1
        if self.danger >= TILT_AT - 1e-9:
            self.tilted = True
            self.left.held = self.right.held = False

    # ----- the rules -----

    def update(self) -> None:
        """Move the flippers and the ball one step, and score what it hit."""
        self.danger = max(0.0, self.danger - STEP / COOL_SECONDS)
        if self.serving:
            for flipper in self.flippers:
                flipper.turn(STEP)
            if self.held(Control.ACTION):
                self.pull = min(1.0, self.pull + STEP / PULL_SECONDS)
            self.ball.position = REST + Vec(0, self.pull * PULL_DEPTH)
            return
        ball = self.ball
        ball.velocity = (ball.velocity + Vec(0, GRAVITY * STEP * STEP)).clamped(FASTEST * STEP)
        count = max(pieces(ball.velocity, BALL_RADIUS), *(f.pieces(STEP) for f in self.flippers))
        hits: list[Hit] = []
        for _ in range(count):
            for flipper in self.flippers:
                flipper.turn(STEP / count)
            ball.position += ball.velocity * (1 / count)
            hits += push_out(ball, self._solids())
            for flipper in self.flippers:
                flipper.strike(ball, STEP)
        ball.velocity = ball.velocity.clamped(FASTEST * STEP)
        self._score_hits(hits)
        if ball.position.y - BALL_RADIUS > HEIGHT:
            self._drain()
        elif self._back_on_plunger():
            self.serving = True
            self.ball.velocity = Vec()

    def _solids(self) -> tuple[Solid, ...]:
        """Return the table, and the gate if the ball is out on the table, falling."""
        along = GATE.b - GATE.a
        out = along.cross(self.ball.position - GATE.a) < 0
        if out and self.ball.velocity.y > 0:
            return (*TABLE, GATE)
        return TABLE

    def _score_hits(self, hits: list[Hit]) -> None:
        seen: set[str] = set()
        for hit in hits:
            tag = hit.solid.tag
            if tag in seen:
                continue
            seen.add(tag)
            if tag.startswith("bumper"):
                self._kick(hit.normal, BUMPER_KICK)
                self.bumped[int(tag.removeprefix("bumper"))] = self.ticks
                self._add(BUMPER_POINTS)
            elif tag == "sling" and self.ball.velocity.dot(hit.normal) > SLING_FIRES * STEP:
                self._kick(hit.normal, SLING_KICK)
                self._add(SLING_POINTS)
            elif tag.startswith("target"):
                self._target(int(tag.removeprefix("target")))

    def _kick(self, normal: Vec, speed: float) -> None:
        """Send the ball off along ``normal`` at least as fast as ``speed`` (a tilt kills it)."""
        if self.tilted:
            return
        out = self.ball.velocity.dot(normal)
        least = speed * STEP
        if out < least:
            self.ball.velocity += normal * (least - out)

    def _target(self, index: int) -> None:
        if index in self.lit:
            self._add(RELIT_POINTS)
            return
        self.lit.add(index)
        self._add(TARGET_POINTS)
        if len(self.lit) == len(TARGET_TOPS):
            self._add(BANK_POINTS)
            self.multiplier = min(MOST_MULTIPLIER, self.multiplier + 1)
            self.lit = set()

    def _add(self, points: int) -> None:
        if not self.tilted:
            self.score += points * self.multiplier

    def _back_on_plunger(self) -> bool:
        ball = self.ball
        resting = ball.velocity.length < SETTLED * STEP
        return ball.position.x > LANE_X and ball.position.y >= REST.y - 0.05 and resting

    def _drain(self) -> None:
        self.drained = Drained(self.ticks)
        self.balls -= 1
        self.multiplier = 1
        self.lit = set()
        self.tilted = False
        self.danger = 0.0
        self.ball.velocity = Vec()
        if self.balls <= 0:
            self.end()
            return
        self.serving = True
        self.ball.position = REST
