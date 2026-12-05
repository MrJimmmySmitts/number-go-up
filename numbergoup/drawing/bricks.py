"""Brick Breaker drawn: plain bricks, paddle and ball (no art yet)."""

from __future__ import annotations

from arcadekit.vector import Vec
from sketchkit.palette import Palette, mix
from sketchkit.sketch import Sketch

from numbergoup.games.brick_court import (
    BALL_RADIUS,
    BRICK_HEIGHT,
    BRICK_WIDTH,
    HEIGHT,
    PADDLE_HEIGHT,
    PADDLE_TOP,
    WALL_TOP,
    WIDTH,
)
from numbergoup.games.bricks import WALLS, Bricks, Colour

GAP = 0.08  # round each brick, in units
SPARE = 0.25  # the radius of a spare ball in the corner
LINE = 1.6  # the height of the top line (spare balls, which wall)
YELLOW = "#EAB308"  # the palette has no yellow; a placeholder until the games are themed
BANNER_AT = 20.0  # the serve note sits in the empty middle, clear of the wall


def brick_colour(colour: Colour, colours: Palette) -> str:
    """Return a brick's fill in the theme."""
    shades = {
        Colour.RED: colours.red,
        Colour.ORANGE: mix(colours.red, colours.amber, 0.6),
        Colour.GREEN: colours.green,
        Colour.YELLOW: mix(colours.amber, YELLOW, 0.8),
    }
    return shades[colour]


def draw(sketch: Sketch, game: Bricks) -> None:
    """Draw the wall, the paddle, the ball, the spare balls and which wall it is."""
    colours = sketch.colours
    sketch.frame(0, 0, WIDTH, HEIGHT)
    for (column, row), colour in game.bricks.items():
        sketch.box(
            column * BRICK_WIDTH + GAP,
            WALL_TOP + row * BRICK_HEIGHT + GAP,
            BRICK_WIDTH - 2 * GAP,
            BRICK_HEIGHT - 2 * GAP,
            fill=brick_colour(colour, colours),
            radius=0.12,
        )
    paddle = game.paddle
    sketch.box(
        paddle.x - paddle.width / 2,
        PADDLE_TOP,
        paddle.width,
        PADDLE_HEIGHT,
        fill=colours.primary,
        radius=PADDLE_HEIGHT / 2,
    )
    if not game.over or game.won:
        sketch.circle(game.ball.position, BALL_RADIUS, fill=colours.text)
    spares = game.balls - 1
    for index in range(max(spares, 0)):
        sketch.circle(Vec(1 + index * 3 * SPARE, LINE), SPARE, fill=colours.muted)
    size = sketch.points(0.9)
    sketch.text(WIDTH - 3, LINE, f"Wall {game.wall} of {WALLS}", colour=colours.muted, points=size)
    if game.won:
        sketch.text(WIDTH / 2, HEIGHT / 2, "Both walls cleared!", points=16, bold=True)


def waiting(game: Bricks) -> bool:
    """Return whether a ball waits on the paddle to be served."""
    return game.serving and not game.over
