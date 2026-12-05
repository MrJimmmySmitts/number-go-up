"""Brick Breaker's colours, from the theme and the cosmetics worn (no toolkit).

A cosmetic is a placeholder until artists draw it: its colour takes the place of
the theme's in its slot. Some slots only tint, so the game still reads: a metal
finish tints the blocks but keeps each kind's colour, the forge's colour is
softened into the theme's surface, and the ball's colour is its cold one (heat
still shows). A trail and a shatter draw only when worn.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from arcadekit.vector import Vec
from sketchkit.palette import Palette, mix
from sketchkit.sketch import Sketch

from numbergoup.games.brick_court import (
    BRICK_HEIGHT,
    BRICK_WIDTH,
    SHOWN_BREAK,
    WALL_TOP,
    BrickCourt,
)
from numbergoup.games.prizes.catalogue import Cosmetic, Slot

FINISH = 0.3  # how much of a metal finish's colour goes into each block
BACKDROP_SOFTENING = 0.75  # how much of the theme's surface a worn forge keeps
TRAIL_LENGTH = 1.6  # behind the ball, in units
TRAIL_WIDTH = 0.3  # in units
SHATTER_REACH = 0.9  # how far a break's ring spreads, in units


@dataclass(frozen=True)
class BrickLook:
    """The colours Brick Breaker is drawn in (``None``: the theme's, or nothing)."""

    ball: str
    paddle: str
    finish: str | None
    backdrop: str | None
    trail: str | None
    shatter: str | None

    def block(self, fill: str) -> str:
        """Return a block's ``fill`` in the metal finish worn."""
        return mix(fill, self.finish, FINISH) if self.finish else fill


def look_of(worn: Mapping[Slot, Cosmetic], colours: Palette) -> BrickLook:
    """Return Brick Breaker's colours: the theme's, with each worn cosmetic's in its slot."""

    def colour(slot: Slot) -> str | None:
        return worn[slot].colour if slot in worn else None

    backdrop = colour(Slot.BACKDROP)
    return BrickLook(
        ball=colour(Slot.BALL) or colours.text,
        paddle=colour(Slot.PADDLE) or colours.primary,
        finish=colour(Slot.BLOCKS),
        backdrop=mix(backdrop, colours.surface, BACKDROP_SOFTENING) if backdrop else None,
        trail=colour(Slot.TRAIL),
        shatter=colour(Slot.SHATTER),
    )


def draw_backdrop(sketch: Sketch, look: BrickLook, width: float, height: float) -> None:
    """Fill the field in the forge worn (nothing for the theme's)."""
    if look.backdrop:
        sketch.box(0, 0, width, height, fill=look.backdrop)


def draw_effects(sketch: Sketch, game: BrickCourt, look: BrickLook) -> None:
    """Draw the trail behind a moving ball and the rings of blocks lately broken, if worn."""
    ball = game.ball
    if look.trail and ball.velocity.length and not game.over:
        tail = ball.position - ball.velocity.normalised() * TRAIL_LENGTH
        sketch.line(tail, ball.position, colour=look.trail, width=sketch.pixels(TRAIL_WIDTH))
    if not look.shatter:
        return
    for (column, row), tick in game.breaks:
        age = (game.ticks - tick) / SHOWN_BREAK
        centre = Vec((column + 0.5) * BRICK_WIDTH, WALL_TOP + (row + 0.5) * BRICK_HEIGHT)
        sketch.circle(centre, 0.2 + SHATTER_REACH * age, line=look.shatter)
