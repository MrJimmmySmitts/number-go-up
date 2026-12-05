"""The court Brick Breaker's variants share: the field, the paddle and the ball (no toolkit).

A subclass of :class:`BrickCourt` says what the blocks are and what striking
one does; the court moves the paddle and the ball, bounces the ball off the
sides, the blocks and the paddle, speeds it up, and loses it past the paddle.

* **Where the ball meets the paddle sets its angle:** straight up off the
  middle, up to 60 degrees off at the ends. Its speed doesn't change.
* **The ball speeds up** after 4 hits and after 12 (a subclass may add more).
* **A ball never runs flatter than 20 degrees**, so it can't bounce side to
  side for ever.
* **A gap above the wall:** the ball can get behind the blocks.

The paddle moves with the left and right keys, or follows the mouse. A ball
waits on the paddle to be served (Enter, up or a click), at the start and after
each one is lost.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from arcadekit.collide import Ball, Box, Hit, Solid, Wall, move, overlap
from arcadekit.core import STEP, STEPS_A_SECOND, ArcadeGame, Control, Phase
from arcadekit.vector import Vec

from numbergoup.games.prizes.catalogue import Cosmetic, Slot

WIDTH = 28.0
HEIGHT = 36.0
COLUMNS = 14
ROWS = 8  # the classic wall's
BRICK_WIDTH = WIDTH / COLUMNS
BRICK_HEIGHT = 1.0
WALL_TOP = 4.0  # the gap above the wall, for the ball to get behind it
PADDLE_TOP = 33.0
PADDLE_HEIGHT = 0.6
PADDLE_WIDTH = 4.0
KEY_SPEED = 36.0  # the paddle, in units a second, moved by the keys
MOUSE_SPEED = 160.0  # ... and the fastest it follows the mouse
BALL_RADIUS = 0.35
SPEEDS = (15.0, 18.5, 22.0, 25.5, 29.0)  # the ball, in units a second, one more each speed-up
SPEED_UP_HITS = (4, 12)
STEEPEST = math.radians(60)  # off the paddle's end, from straight up
FLATTEST = math.radians(20)  # the shallowest a ball may travel, so it never runs flat
SERVE_SPREAD = math.radians(30)  # a serve goes up, up to this far either way
BALLS = 3
SHOWN_BREAK = STEPS_A_SECOND * 3 // 10  # how long a block's breaking shows: 0.3 s

Brick = tuple[int, int]  # (column, row)


def brick_box(brick: Brick) -> Box:
    """Return the box a brick fills."""
    column, row = brick
    left = column * BRICK_WIDTH
    top = WALL_TOP + row * BRICK_HEIGHT
    return Box(left, top, left + BRICK_WIDTH, top + BRICK_HEIGHT, tag="brick")


@dataclass(frozen=True)
class Paddle:
    """The paddle: its middle and width."""

    x: float
    width: float

    @property
    def box(self) -> Box:
        """Return the box it fills."""
        half = self.width / 2
        return Box(self.x - half, PADDLE_TOP, self.x + half, PADDLE_TOP + PADDLE_HEIGHT, "paddle")


SIDES: tuple[Solid, ...] = (
    Wall(Vec(0, HEIGHT + 10), Vec(0, 0), tag="left"),
    Wall(Vec(0, 0), Vec(WIDTH, 0), tag="top"),
    Wall(Vec(WIDTH, 0), Vec(WIDTH, HEIGHT + 10), tag="right"),
)


class BrickCourt(ArcadeGame):
    """The paddle and the ball among a wall of blocks; a subclass says what the blocks do.

    A subclass gives :meth:`has_block`, :meth:`strike`, :meth:`wall_done` and
    :meth:`finish_wall`, and may use :meth:`on_paddle`, :meth:`in_play` and
    :meth:`top_reached`.
    """

    width = WIDTH
    height = HEIGHT

    def __init__(self, seed: int, paddle_width: float = PADDLE_WIDTH, balls: int = BALLS) -> None:
        """Start a game: ``balls`` balls, the first waiting on a paddle ``paddle_width`` wide."""
        super().__init__(seed)
        self.wall = 1
        self.balls = balls  # left, counting the one in play
        self.paddle = Paddle(WIDTH / 2, paddle_width)
        self.target: float | None = None  # where the mouse wants the paddle
        self.ball = Ball(Vec(), Vec(), BALL_RADIUS)
        self.serving = True  # the ball waits on the paddle
        self.hits = 0
        self.speed_ups: set[str] = set()  # what has sped the ball up: "4", "12", and so on
        self.broken: list[Brick] = []  # what the last step broke
        self.breaks: list[tuple[Brick, int]] = []  # what broke lately, and on which step
        self.worn: Mapping[Slot, Cosmetic] = {}  # what it's drawn in (the rules don't read it)

    # ----- what a subclass says -----

    def has_block(self, brick: Brick) -> bool:
        """Return whether there's a block at ``brick`` for the ball to hit."""
        raise NotImplementedError

    def strike(self, brick: Brick) -> bool:
        """Do what the ball's hit does to the block at ``brick``; return whether it counts.

        A hit that counts is one towards the speed-ups.
        """
        raise NotImplementedError

    def wall_done(self) -> bool:
        """Return whether the wall is cleared."""
        raise NotImplementedError

    def finish_wall(self) -> None:
        """Finish a cleared wall: build the next, or end the game."""
        raise NotImplementedError

    def on_paddle(self) -> None:
        """Note the ball bouncing off the paddle (nothing, here)."""

    def in_play(self) -> None:
        """Note a step with the ball in play, before it moves (nothing, here)."""

    def top_reached(self) -> None:
        """Note the ball reaching the back wall (nothing, here)."""

    # ----- what the UI reads -----

    @property
    def speed(self) -> float:
        """Return the ball's speed now, in units a second."""
        return SPEEDS[min(len(self.speed_ups), len(SPEEDS) - 1)]

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Start on any move; serve on up or the main button; keys take over from the mouse."""
        if control in (Control.LEFT, Control.RIGHT):
            self.target = None
        self.start()
        if control in (Control.UP, Control.ACTION):
            self.serve()

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        """Serve (a click)."""
        del y, alt
        self.target = x
        self.start()
        self.serve()

    def aimed(self, x: float, y: float) -> None:
        """Follow the mouse (before the first serve, at once)."""
        del y
        self.target = x
        if self.phase is Phase.READY:
            self.place(x)

    # ----- the rules -----

    def serve(self) -> None:
        """Send the waiting ball up, at a slight angle either way."""
        if not self.serving or self.over:
            return
        self.serving = False
        angle = self.random.uniform(-SERVE_SPREAD, SERVE_SPREAD)
        self.ball.velocity = self._heading(angle)

    def update(self) -> None:
        """Move the paddle, then the ball; strike what it hits."""
        self._move_paddle()
        self.broken = []
        if self.serving:
            self.rest()
            return
        self.in_play()
        if self.over:
            return
        hits = move(self.ball, SIDES + tuple(self._near()))
        self._hit(hits)
        self._note_breaks()
        self._off_paddle()
        self._keep_steep()
        if self.ball.position.y - BALL_RADIUS > HEIGHT:
            self._lose()
        elif self.wall_done():
            self.finish_wall()
            if not self.over:
                self.serving = True
                self.rest()

    def place(self, x: float) -> None:
        """Put the paddle's middle at ``x``, kept on the field (a waiting ball goes with it)."""
        half = self.paddle.width / 2
        self.paddle = Paddle(min(max(x, half), WIDTH - half), self.paddle.width)
        if self.serving:
            self.rest()

    def rest(self) -> None:
        """Sit the ball on the paddle, still."""
        self.ball.position = Vec(self.paddle.x, PADDLE_TOP - BALL_RADIUS)
        self.ball.velocity = Vec()

    def stop(self) -> None:
        """End the game with the ball where it is."""
        self.ball.velocity = Vec()
        self.end()

    def _move_paddle(self) -> None:
        if self.target is not None:
            most = MOUSE_SPEED * STEP
            self.place(self.paddle.x + max(-most, min(most, self.target - self.paddle.x)))
            return
        way = self.held(Control.RIGHT) - self.held(Control.LEFT)
        if way:
            self.place(self.paddle.x + way * KEY_SPEED * STEP)

    def _near(self) -> list[Box]:
        """Return the boxes of the blocks the ball could reach this step."""
        x, y = self.ball.position.x, self.ball.position.y
        reach = BALL_RADIUS + 1.0
        columns = range(int((x - reach) // BRICK_WIDTH), int((x + reach) // BRICK_WIDTH) + 1)
        top, bottom = y - reach - WALL_TOP, y + reach - WALL_TOP
        rows = range(int(top // BRICK_HEIGHT), int(bottom // BRICK_HEIGHT) + 1)
        return [brick_box((c, r)) for c in columns for r in rows if self.has_block((c, r))]

    def _hit(self, hits: list[Hit]) -> None:
        for hit in hits:
            solid = hit.solid
            if solid.tag == "top":
                self.top_reached()
            if not isinstance(solid, Box) or solid.tag != "brick":
                continue
            brick = (round(solid.left / BRICK_WIDTH), round(solid.top - WALL_TOP))
            if not self.has_block(brick) or not self.strike(brick):
                continue
            self.hits += 1
            for count in SPEED_UP_HITS:
                if self.hits >= count:
                    self.speed_ups.add(str(count))
            self.ball.velocity = self.ball.velocity.normalised() * (self.speed * STEP)

    def _note_breaks(self) -> None:
        """Keep what broke in the last :data:`SHOWN_BREAK` steps, for drawing."""
        since = self.ticks - SHOWN_BREAK
        self.breaks = [(b, t) for b, t in self.breaks if t > since]
        self.breaks.extend((brick, self.ticks) for brick in self.broken)

    def _off_paddle(self) -> None:
        """Send a falling ball that meets the paddle's top back up, angled by where it met."""
        ball = self.ball
        if ball.velocity.y <= 0 or ball.position.y > PADDLE_TOP + PADDLE_HEIGHT / 2:
            return
        if overlap(ball.position, BALL_RADIUS, self.paddle.box) is None:
            return
        reach = self.paddle.width / 2 + BALL_RADIUS
        offset = max(-1.0, min(1.0, (ball.position.x - self.paddle.x) / reach))
        ball.position = Vec(ball.position.x, PADDLE_TOP - BALL_RADIUS)
        ball.velocity = self._heading(offset * STEEPEST)
        self.on_paddle()

    def _keep_steep(self) -> None:
        """Turn a ball that runs too flat (it would bounce side to side for ever) steeper."""
        velocity = self.ball.velocity
        speed = velocity.length
        if not speed:
            return
        least = speed * math.sin(FLATTEST)
        if abs(velocity.y) >= least:
            return
        down = 1.0 if velocity.y > 0 else -1.0
        across = math.copysign(math.sqrt(speed**2 - least**2), velocity.x or 1.0)
        self.ball.velocity = Vec(across, down * least)

    def _heading(self, angle: float) -> Vec:
        """Return the ball's velocity a step at ``angle`` from straight up, at its speed."""
        return Vec(math.sin(angle), -math.cos(angle)) * (self.speed * STEP)

    def _lose(self) -> None:
        self.balls -= 1
        if self.balls <= 0:
            self.stop()
            return
        self.serving = True
        self.rest()
