"""Brick Breaker, Might's game: the classic (no toolkit).

A wall of bricks hangs near the top of the field. Bounce the ball off the
paddle to break them; a ball that gets past the paddle is lost, and losing the
last of the three ends the game. Clear the wall and a second one is built;
clear that too and the game is won. The field, the paddle and the ball are
the court's (:mod:`numbergoup.games.brick_court`), shared with the forge.

As in the original:

* **Rows are worth more the higher they are:** two rows each of yellow (1
  point), green (3), orange (5) and red (7), so two walls are worth 896.
* **The ball speeds up** after 4 hits, after 12, and the first time it breaks
  an orange brick and a red one.
* **The paddle shrinks to half** the first time the ball breaks through to the
  back wall.
"""

from __future__ import annotations

from enum import Enum

from numbergoup.games.brick_court import (
    COLUMNS,
    PADDLE_WIDTH,
    ROWS,
    Brick,
    BrickCourt,
    Paddle,
)

SHRUNK_WIDTH = PADDLE_WIDTH / 2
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


class Bricks(BrickCourt):
    """One game of Brick Breaker. The score is the points of the bricks broken."""

    def __init__(self, seed: int) -> None:
        """Start a game: a full wall, three balls, the first waiting on the paddle."""
        super().__init__(seed)
        self.bricks: dict[Brick, Colour] = {}
        self.shrunk = False
        self._build()
        self.rest()

    def has_block(self, brick: Brick) -> bool:
        """Return whether a brick is still at ``brick``."""
        return brick in self.bricks

    def strike(self, brick: Brick) -> bool:
        """Break the brick: its points, and a speed-up for the first orange and red."""
        colour = self.bricks.pop(brick)
        self.broken.append(brick)
        self.score += colour.points
        if colour in (Colour.ORANGE, Colour.RED):
            self.speed_ups.add(colour.key)
        return True

    def wall_done(self) -> bool:
        """Return whether every brick is broken."""
        return not self.bricks

    def finish_wall(self) -> None:
        """Build the second wall, or win after it."""
        if self.wall >= WALLS:
            self.won = True
            self.stop()
            return
        self.wall += 1
        self._build()

    def top_reached(self) -> None:
        """Shrink the paddle to half, the first time."""
        if self.shrunk:
            return
        self.shrunk = True
        self.paddle = Paddle(self.paddle.x, SHRUNK_WIDTH)
        self.place(self.paddle.x)

    def _build(self) -> None:
        self.bricks = {(c, r): row_colour(r) for r in range(ROWS) for c in range(COLUMNS)}
