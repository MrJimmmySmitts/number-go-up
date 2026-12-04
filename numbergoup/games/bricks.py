"""Brick Breaker, Might's game: the classic (no toolkit).

A wall of bricks hangs near the top of the field. Bounce the ball off the
paddle to break them; a ball that gets past the paddle is lost, and losing the
last of the three ends the game. Clear the wall and a second one is built;
clear that too and the game is won.

As in the original:

* **Rows are worth more the higher they are:** two rows each of yellow (1
  point), green (3), orange (5) and red (7), so two walls are worth 896.
* **Where the ball meets the paddle sets its angle:** straight up off the
  middle, up to 60 degrees off at the ends. Its speed doesn't change.
* **The ball speeds up** after 4 hits, after 12, and the first time it breaks
  an orange brick and a red one.
* **The paddle shrinks to half** the first time the ball breaks through to the
  back wall.
* **A gap above the wall:** the ball can get behind the bricks and break them
  from above.

The paddle moves with the left and right keys, or follows the mouse. A ball
waits on the paddle to be served (Enter, up or a click), at the start and after
each one is lost.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from numbergoup.games.arcade.collide import Ball, Box, Hit, Solid, Wall, move, overlap
from numbergoup.games.arcade.core import STEP, ArcadeGame, Control, Phase
from numbergoup.games.arcade.vector import Vec

WIDTH = 28.0
HEIGHT = 36.0
COLUMNS = 14
ROWS = 8
BRICK_WIDTH = WIDTH / COLUMNS
BRICK_HEIGHT = 1.0
WALL_TOP = 4.0  # the gap above the wall, for the ball to get behind it
PADDLE_TOP = 33.0
PADDLE_HEIGHT = 0.6
PADDLE_WIDTH = 4.0
SHRUNK_WIDTH = PADDLE_WIDTH / 2
KEY_SPEED = 36.0  # the paddle, in units a second, moved by the keys
MOUSE_SPEED = 160.0  # ... and the fastest it follows the mouse
BALL_RADIUS = 0.35
SPEEDS = (15.0, 18.5, 22.0, 25.5, 29.0)  # the ball, in units a second, one more each speed-up
SPEED_UP_HITS = (4, 12)
STEEPEST = math.radians(60)  # off the paddle's end, from straight up
FLATTEST = math.radians(20)  # the shallowest a ball may travel, so it never runs flat
SERVE_SPREAD = math.radians(30)  # a serve goes up, up to this far either way
BALLS = 3
WALLS = 2


class Colour(Enum):
    """A brick's colour: (key, points). Two rows of each, red at the top."""

    RED = ("red", 7)
    ORANGE = ("orange", 5)
    GREEN = ("green", 3)
    YELLOW = ("yellow", 1)

    def __init__(self, key: str, points: int) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.points = points


def row_colour(row: int) -> Colour:
    """Return the colour of row ``row`` (0 is the top)."""
    return list(Colour)[row // 2]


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


class Bricks(ArcadeGame):
    """One game of Brick Breaker. The score is the points of the bricks broken."""

    width = WIDTH
    height = HEIGHT

    def __init__(self, seed: int) -> None:
        """Start a game: a full wall, three balls, the first waiting on the paddle."""
        super().__init__(seed)
        self.bricks: dict[Brick, Colour] = {}
        self.wall = 1
        self.balls = BALLS  # left, counting the one in play
        self.paddle = Paddle(WIDTH / 2, PADDLE_WIDTH)
        self.target: float | None = None  # where the mouse wants the paddle
        self.ball = Ball(Vec(), Vec(), BALL_RADIUS)
        self.serving = True  # the ball waits on the paddle
        self.hits = 0
        self.speed_ups: set[str] = set()  # what has sped the ball up: "4", "12", colours
        self.shrunk = False
        self.broken: list[Brick] = []  # what the last step broke
        self._build()
        self._rest()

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
            self._place(x)

    # ----- the rules -----

    def serve(self) -> None:
        """Send the waiting ball up, at a slight angle either way."""
        if not self.serving or self.over:
            return
        self.serving = False
        angle = self.random.uniform(-SERVE_SPREAD, SERVE_SPREAD)
        self.ball.velocity = self._heading(angle)

    def update(self) -> None:
        """Move the paddle, then the ball; break what it hits."""
        self._move_paddle()
        self.broken = []
        if self.serving:
            self._rest()
            return
        hits = move(self.ball, SIDES + tuple(self._near()))
        self._hit(hits)
        self._off_paddle()
        self._keep_steep()
        if self.ball.position.y - BALL_RADIUS > HEIGHT:
            self._lose()
        elif not self.bricks:
            self._cleared()

    def _move_paddle(self) -> None:
        if self.target is not None:
            most = MOUSE_SPEED * STEP
            self._place(self.paddle.x + max(-most, min(most, self.target - self.paddle.x)))
            return
        way = self.held(Control.RIGHT) - self.held(Control.LEFT)
        if way:
            self._place(self.paddle.x + way * KEY_SPEED * STEP)

    def _place(self, x: float) -> None:
        half = self.paddle.width / 2
        self.paddle = Paddle(min(max(x, half), WIDTH - half), self.paddle.width)
        if self.serving:
            self._rest()

    def _rest(self) -> None:
        self.ball.position = Vec(self.paddle.x, PADDLE_TOP - BALL_RADIUS)
        self.ball.velocity = Vec()

    def _near(self) -> list[Box]:
        """Return the boxes of the bricks the ball could reach this step."""
        x, y = self.ball.position.x, self.ball.position.y
        reach = BALL_RADIUS + 1.0
        columns = range(int((x - reach) // BRICK_WIDTH), int((x + reach) // BRICK_WIDTH) + 1)
        top, bottom = y - reach - WALL_TOP, y + reach - WALL_TOP
        rows = range(int(top // BRICK_HEIGHT), int(bottom // BRICK_HEIGHT) + 1)
        return [brick_box((c, r)) for c in columns for r in rows if (c, r) in self.bricks]

    def _hit(self, hits: list[Hit]) -> None:
        for hit in hits:
            solid = hit.solid
            if solid.tag == "top" and not self.shrunk:
                self.shrunk = True
                self.paddle = Paddle(self.paddle.x, SHRUNK_WIDTH)
                self._place(self.paddle.x)
            if not isinstance(solid, Box) or solid.tag != "brick":
                continue
            brick = (round(solid.left / BRICK_WIDTH), round(solid.top - WALL_TOP))
            colour = self.bricks.pop(brick, None)
            if colour is None:
                continue
            self.broken.append(brick)
            self.score += colour.points
            self.hits += 1
            for count in SPEED_UP_HITS:
                if self.hits >= count:
                    self.speed_ups.add(str(count))
            if colour in (Colour.ORANGE, Colour.RED):
                self.speed_ups.add(colour.key)
            self.ball.velocity = self.ball.velocity.normalised() * (self.speed * STEP)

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
            self.ball.velocity = Vec()
            self.end()
            return
        self.serving = True
        self._rest()

    def _cleared(self) -> None:
        if self.wall >= WALLS:
            self.won = True
            self.ball.velocity = Vec()
            self.end()
            return
        self.wall += 1
        self._build()
        self.serving = True
        self._rest()

    def _build(self) -> None:
        self.bricks = {(c, r): row_colour(r) for r in range(ROWS) for c in range(COLUMNS)}
