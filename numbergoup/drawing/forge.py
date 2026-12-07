"""The forge drawn: placeholder blocks, the blade's quality and the ball's heat (no toolkit).

Two lines above the wall: the commission and the last blade's grade, the spare
balls; then the blade's quality as a bar in its grade's rarity colour, the
grade, the ball's heat and the quenches left. A line under the paddle says what
the level gives the smith. Each block is a plain box in a colour, with a letter for
anything but plain iron, and dots for carbon's health still to take (the letter
moves left to make room); where Eye sees a crack or rust spreading next is
outlined. The ball's colour is its heat. :func:`draw_bricks` draws either of Brick Breaker's
variants, for the UIs' specs.
"""

from __future__ import annotations

from arcadekit.vector import Vec
from sketchkit.palette import Palette, mix
from sketchkit.sketch import Sketch

from numbergoup.drawing import bricks as classic
from numbergoup.drawing.brick_look import BrickLook, draw_backdrop, draw_effects, look_of
from numbergoup.games.brick_court import (
    BALL_RADIUS,
    BRICK_HEIGHT,
    BRICK_WIDTH,
    HEIGHT,
    PADDLE_HEIGHT,
    PADDLE_TOP,
    WALL_TOP,
    WIDTH,
    BrickCourt,
)
from numbergoup.games.bricks import Bricks
from numbergoup.games.forge.blade import BEST
from numbergoup.games.forge.blocks import Block, Kind
from numbergoup.games.forge.game import Forge
from numbergoup.palette import rarity_colour

GAP = 0.08  # round each block, in units
PIP = 0.1  # a health dot's radius
TOP_LINE = 1.2
SECOND_LINE = 2.9
BAR = (0.8, 9.0, 0.7)  # the quality bar's left, width and height
SPARE = 0.25  # a spare ball's radius
HEAT_WORDS = ("Cold", "Warm", "Hot", "White hot")
LETTERS = {
    Kind.ORE: "o",
    Kind.CARBON: "C",
    Kind.SLAG: "s",
    Kind.CRACK: "x",
    Kind.RUST: "r",
    Kind.ANVIL: "#",
}


def draw_bricks(sketch: Sketch, game: Bricks | Forge) -> None:
    """Draw either of Brick Breaker's variants."""
    if isinstance(game, Forge):
        draw(sketch, game)
    else:
        classic.draw(sketch, game)


def waiting(game: BrickCourt) -> bool:
    """Return whether a ball waits on the paddle to be served."""
    return game.serving and not game.over


def header_text(game: Forge) -> tuple[str, str, str, str, str]:
    """Return the lines above the wall.

    The commission, the last blade (or ``""``), the grade and quality now, the
    heat, and the quenches left.
    """
    last = f"Last blade: {game.blades[-1].label}" if game.blades else ""
    return (
        f"{game.wall}. {game.commission.name}",
        last,
        f"{game.grade.label} · {round(game.quality)}",
        HEAT_WORDS[game.heat],
        f"Quench ×{game.quenches}",
    )


def block_colour(kind: Kind, colours: Palette) -> str:
    """Return a block's fill in the theme: good ones cool, bad ones warm."""
    return {
        Kind.IRON: mix(colours.muted, colours.surface, 0.45),
        Kind.ORE: colours.green,
        Kind.CARBON: colours.primary,
        Kind.SLAG: mix(colours.red, colours.muted, 0.55),
        Kind.CRACK: mix(colours.red, colours.surface, 0.35),
        Kind.RUST: mix(colours.red, colours.amber, 0.5),
        Kind.ANVIL: mix(colours.text, colours.surface, 0.25),
    }[kind]


def heat_colour(heat: int, colours: Palette, cold: str | None = None) -> str:
    """Return the ball's colour at ``heat`` (``cold``: its cold colour, if not the theme's)."""
    hot = (colours.amber, colours.red, mix(colours.amber, "#FFFFFF", 0.75))
    return (cold or colours.text, *hot)[heat]


def draw(sketch: Sketch, game: Forge) -> None:
    """Draw the lines above the wall, the wall, the paddle, the ball and the level's line."""
    colours = sketch.colours
    look = look_of(game.worn, colours)
    sketch.frame(0, 0, WIDTH, HEIGHT)
    draw_backdrop(sketch, look, WIDTH, HEIGHT)
    _header(sketch, game, look)
    for brick, block in game.blocks.items():
        _block(sketch, brick, block, look)
    for column, row in game.warnings():
        sketch.box(
            column * BRICK_WIDTH,
            WALL_TOP + row * BRICK_HEIGHT,
            BRICK_WIDTH,
            BRICK_HEIGHT,
            line=colours.amber,
            radius=0.12,
        )
    paddle = game.paddle
    sketch.box(
        paddle.x - paddle.width / 2,
        PADDLE_TOP,
        paddle.width,
        PADDLE_HEIGHT,
        fill=look.paddle,
        radius=PADDLE_HEIGHT / 2,
    )
    draw_effects(sketch, game, look)
    if not game.over:
        hottest = game.heat == len(HEAT_WORDS) - 1
        sketch.circle(
            game.ball.position,
            BALL_RADIUS,
            fill=heat_colour(game.heat, colours, look.ball),
            line=colours.red if hottest else None,
        )
    sketch.text(
        WIDTH / 2,
        HEIGHT - 1.2,
        game.stats.summary,
        colour=colours.muted,
        points=sketch.points(0.7),
    )


def _header(sketch: Sketch, game: Forge, look: BrickLook) -> None:
    colours = sketch.colours
    name, last, grade, heat, quench = header_text(game)
    size = sketch.points(0.8)
    sketch.text(7, TOP_LINE, name, points=size, bold=True)
    if last:
        sketch.text(17, TOP_LINE, last, colour=colours.muted, points=size)
    for index in range(max(game.balls - 1, 0)):
        sketch.circle(Vec(WIDTH - 1 - index * 3 * SPARE, TOP_LINE), SPARE, fill=colours.muted)
    left, width, height = BAR
    top = SECOND_LINE - height / 2
    shade = rarity_colour(game.grade.rarity, colours)
    sketch.box(left, top, width, height, fill=colours.track, radius=height / 2)
    if game.quality > 0:
        filled = width * game.quality / BEST
        sketch.box(left, top, filled, height, fill=shade, radius=height / 2)
    sketch.text(13.5, SECOND_LINE, grade, colour=shade, points=size, bold=True)
    heat_shade = heat_colour(game.heat, colours, look.ball)
    sketch.text(19, SECOND_LINE, heat, colour=heat_shade, points=size)
    sketch.text(24.5, SECOND_LINE, quench, colour=colours.muted, points=size)


def _block(sketch: Sketch, brick: tuple[int, int], block: Block, look: BrickLook) -> None:
    colours = sketch.colours
    column, row = brick
    x, y = column * BRICK_WIDTH, WALL_TOP + row * BRICK_HEIGHT
    kind = block.kind
    sketch.box(
        x + GAP,
        y + GAP,
        BRICK_WIDTH - 2 * GAP,
        BRICK_HEIGHT - 2 * GAP,
        fill=look.block(block_colour(kind, colours)),
        radius=0.12,
    )
    letter = LETTERS.get(kind)
    pips = block.health if block.health > 1 else 0
    if letter:
        sketch.text(
            x + (0.55 if pips else BRICK_WIDTH / 2),
            y + BRICK_HEIGHT / 2,
            letter,
            colour=colours.bg,
            points=sketch.points(0.65),
            bold=True,
        )
    for index in range(pips):
        across = x + BRICK_WIDTH - 0.3 - index * 0.28
        sketch.circle(Vec(across, y + BRICK_HEIGHT / 2), PIP, fill=colours.bg)
