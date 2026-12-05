"""Snake's levels drawn: placeholder shapes for the cast until the art comes (no toolkit).

A line above the board says the level, the goal and how far along it is, and
the length; a line under it, what Hearth gives the snake. Each thing is a plain
shape in a colour, with a letter for an enemy and dots for health still to take,
so the cast reads at a glance on a phone.
The snake shows where it's stalled. :func:`draw_snake` draws either of Snake's
variants, for the UIs' specs.
"""

from __future__ import annotations

from arcadekit.vector import Vec
from sketchkit.palette import Palette
from sketchkit.sketch import XY, Sketch

from numbergoup.drawing import snake as classic
from numbergoup.drawing.snake_look import SnakeLook, draw_trail, look_of
from numbergoup.games.snake import COLUMNS, ROWS, Snake
from numbergoup.games.snake_levels.game import BOTTOM, TOP, SnakeLevels
from numbergoup.games.snake_levels.rooms import Goal
from numbergoup.games.snake_levels.things import Kind, Thing

GAP = 0.08  # between cells, in cells
PIP = 0.08  # a health dot's radius, in cells
LETTERS = {
    Kind.BUNNY: "b",
    Kind.BEETLE: "B",
    Kind.MOTH: "m",
    Kind.MOUSE: "r",
    Kind.VACUUM: "V",
}


def draw_snake(sketch: Sketch, game: Snake | SnakeLevels) -> None:
    """Draw either of Snake's variants."""
    if isinstance(game, SnakeLevels):
        draw(sketch, game)
    else:
        classic.draw(sketch, game)


def draw(sketch: Sketch, game: SnakeLevels) -> None:
    """Draw the line above the board, the board, its things, the apples and the snake."""
    colours = sketch.colours
    _header(sketch, game)
    sketch.text(
        COLUMNS / 2,
        TOP + ROWS + BOTTOM / 2,
        game.stats.summary,
        colour=colours.muted,
        points=sketch.points(0.5),
    )
    sketch.frame(0, TOP, COLUMNS, ROWS)
    look = look_of(game.worn, colours)
    for row in range(ROWS):
        for column in range(row % 2, COLUMNS, 2):  # a faint chequer to count cells by
            sketch.box(column, TOP + row, 1, 1, fill=look.board)
    for thing in game.things:
        _thing(sketch, thing, open_door=game.door_open)
    for x, y in game.apples:
        sketch.circle(Vec(x + 0.5, TOP + y + 0.5), classic.APPLE, fill=look.apple)
    _snake(sketch, game, look)


def header_text(game: SnakeLevels) -> tuple[str, str, str]:
    """Return the line above the board: the level, the goal so far, and the length."""
    room = game.room
    if room.goal is Goal.ENEMIES:
        left = len(game.enemies)
        goal = f"{room.aim}: {left} left"
    elif room.goal is Goal.DOOR and game.door_open:
        goal = "The door is open: reach it"
    else:
        goal = f"{room.aim}: {min(game.eaten, room.apples)} of {room.apples}"
    return f"Level {game.level}: {room.name}", goal, f"Length {game.length}"


def _header(sketch: Sketch, game: SnakeLevels) -> None:
    level, goal, length = header_text(game)
    size = sketch.points(0.55)
    sketch.text(COLUMNS * 0.17, TOP / 2, level, points=size, bold=True)
    sketch.text(COLUMNS * 0.55, TOP / 2, goal, points=size)
    sketch.text(COLUMNS * 0.9, TOP / 2, length, points=size, bold=True)


def _thing(sketch: Sketch, thing: Thing, *, open_door: bool) -> None:
    colours = sketch.colours
    x, y = thing.cell[0], TOP + thing.cell[1]
    kind = thing.kind
    if kind is Kind.COBWEB:
        sketch.line(XY(x + 0.15, y + 0.15), XY(x + 0.85, y + 0.85), colour=colours.muted)
        sketch.line(XY(x + 0.85, y + 0.15), XY(x + 0.15, y + 0.85), colour=colours.muted)
        sketch.circle(Vec(x + 0.5, y + 0.5), 0.25, line=colours.muted)
        return
    if kind is Kind.DUST:
        sketch.circle(Vec(x + 0.5, y + 0.6), 0.22, fill=colours.muted)
        return
    if kind.enemy:
        _enemy(sketch, thing, colours)
        return
    fill = {
        Kind.STONE: colours.muted,
        Kind.CRATE: colours.purple if thing.treasure else colours.amber,
        Kind.DOOR: colours.green if open_door else colours.red,
    }[kind]
    sketch.box(x + GAP, y + GAP, 1 - 2 * GAP, 1 - 2 * GAP, fill=fill, radius=0.1)
    if kind is Kind.CRATE:
        _pips(sketch, thing, colours.text)


def _enemy(sketch: Sketch, thing: Thing, colours: Palette) -> None:
    fill = {
        Kind.BUNNY: colours.faint,
        Kind.BEETLE: colours.green,
        Kind.MOTH: colours.purple,
        Kind.MOUSE: colours.amber,
        Kind.VACUUM: colours.text,
    }[thing.kind]
    x, y = thing.cell[0], TOP + thing.cell[1]
    centre = Vec(x + 0.5, y + 0.5)
    sketch.circle(centre, 0.42, fill=fill, line=colours.red if thing.rest else None)
    sketch.text(
        centre.x, centre.y, LETTERS[thing.kind], colour=colours.bg, points=sketch.points(0.6)
    )
    _pips(sketch, thing, colours.text)


def _pips(sketch: Sketch, thing: Thing, colour: str) -> None:
    """Draw a dot under ``thing`` for each point of health it has, when it has more than 1."""
    health = thing.health or 0
    if health < 2:
        return
    x, y = thing.cell[0], TOP + thing.cell[1]
    shown = min(health, 5)
    for index in range(shown):
        across = x + 0.5 + (index - (shown - 1) / 2) * 0.18
        sketch.circle(Vec(across, y + 0.9), PIP, fill=colour)


def _snake(sketch: Sketch, game: SnakeLevels, look: SnakeLook) -> None:
    colours = sketch.colours
    size = 1 - 2 * GAP
    for index, (x, y) in enumerate(reversed(game.body)):
        head = index == len(game.body) - 1
        fill = look.head if head else look.body
        sketch.box(x + GAP, TOP + y + GAP, size, size, fill=fill, radius=0.2)
    if look.trail is not None:
        draw_trail(sketch, game.body, TOP, look.trail)
    hx, hy = game.head
    if game.stalled and game.bumped is not None:
        bx, by = game.bumped
        if 0 <= bx < COLUMNS and 0 <= by < ROWS:
            sketch.box(bx, TOP + by, 1, 1, line=colours.red)
        sketch.box(hx + GAP, TOP + hy + GAP, size, size, line=colours.amber, radius=0.2)
    if game.crash is not None:
        if game.crash.into == "self":
            x, y = game.crash.cell
            sketch.circle(Vec(x + 0.5, TOP + y + 0.5), 0.3, line=look.crash)
        sketch.box(hx + GAP, TOP + hy + GAP, size, size, line=look.crash, radius=0.2)
