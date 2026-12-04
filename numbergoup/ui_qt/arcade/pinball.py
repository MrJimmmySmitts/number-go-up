"""Pinball on screen: the table in plain lines and shapes (no art yet), and its spec."""

from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtCore import Qt

from numbergoup.games.arcade.collide import Box, Post, Wall
from numbergoup.games.arcade.core import Control
from numbergoup.games.arcade.flipper import Flipper
from numbergoup.games.arcade.vector import Vec
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.pinball import (
    BALL_RADIUS,
    GATE,
    HEIGHT,
    LANE_FLOOR,
    LANE_X,
    MIDDLE,
    PULL_DEPTH,
    TABLE,
    WIDTH,
    Pinball,
)
from numbergoup.ui_qt.arcade.sketch import Sketch
from numbergoup.ui_qt.arcade.spec import GameSpec
from numbergoup.ui_qt.style import mix

Key = Qt.Key
KEYS: Mapping[Key, Control] = {
    Key.Key_Left: Control.LEFT,
    Key.Key_A: Control.LEFT,
    Key.Key_Z: Control.LEFT,
    Key.Key_Right: Control.RIGHT,
    Key.Key_D: Control.RIGHT,
    Key.Key_Slash: Control.RIGHT,
    Key.Key_Down: Control.ACTION,
    Key.Key_S: Control.ACTION,
    Key.Key_Return: Control.ACTION,  # once a game is over, Enter starts a new one
    Key.Key_Enter: Control.ACTION,
    Key.Key_Up: Control.UP,
    Key.Key_W: Control.UP,
}
WALL_WIDTH = 0.15  # in units
NOTE_Y = 18.5  # where the multiplier and warnings show
SPARE_Y = 34.6  # spare balls sit below the left slope


def _width(sketch: Sketch, units: float) -> float:
    return units * sketch.fit.scale


def _flipper(sketch: Sketch, bar: Flipper, colour: str) -> None:
    sketch.line(bar.pivot, bar.tip, colour=colour, width=_width(sketch, 2 * bar.radius))


def draw(sketch: Sketch, game: Pinball) -> None:
    """Draw the table, the flippers, the plunger, the ball and what's lit."""
    colours = sketch.colours
    sketch.frame(0, 0, WIDTH, HEIGHT)
    line = _width(sketch, WALL_WIDTH)
    for solid in TABLE:
        if isinstance(solid, Wall) and solid.tag != "plunger":
            colour = colours.amber if solid.tag == "sling" else colours.muted
            sketch.line(
                solid.a, solid.b, colour=colour, width=line * (2 if solid.tag == "sling" else 1)
            )
        elif isinstance(solid, Post):
            index = int(solid.tag.removeprefix("bumper"))
            lit = game.lit_bumper(index)
            fill = colours.primary if lit else mix(colours.primary, colours.surface, 0.7)
            sketch.circle(solid.centre, solid.radius, fill=fill, line=colours.primary)
        elif isinstance(solid, Box):
            index = int(solid.tag.removeprefix("target"))
            shown = colours.amber if index in game.lit else None
            width, height = solid.right - solid.left, solid.bottom - solid.top
            sketch.box(solid.left, solid.top, width, height, fill=shown, line=colours.amber)
    sketch.line(GATE.a, GATE.b, colour=colours.faint, width=line)
    face = LANE_FLOOR + game.pull * PULL_DEPTH
    sketch.box(LANE_X, face, WIDTH - LANE_X, HEIGHT - face, fill=colours.track, line=colours.muted)
    flipper_colour = colours.faint if game.tilted else colours.primary
    for bar in game.flippers:
        _flipper(sketch, bar, flipper_colour)
    if not game.over:
        sketch.circle(game.ball.position, BALL_RADIUS, fill=colours.text)
    for index in range(max(game.balls - 1, 0)):
        sketch.circle(Vec(1.0 + index * 1.4, SPARE_Y), BALL_RADIUS, fill=colours.muted)
    size = sketch.points(1.1)
    if game.tilted:
        sketch.text(MIDDLE, NOTE_Y, "TILT", colour=colours.red, points=size * 1.6, bold=True)
    elif game.warned:
        sketch.text(MIDDLE, NOTE_Y, "Careful!", colour=colours.amber, points=size, bold=True)
    elif game.multiplier > 1:
        sketch.text(
            MIDDLE, NOTE_Y, f"{game.multiplier}×", colour=colours.amber, points=size, bold=True
        )


def waiting(game: Pinball) -> bool:
    """Return whether a ball waits on the plunger, not yet pulled."""
    return game.serving and game.pull == 0 and not game.over


SPEC = GameSpec(
    Cabinet.PINBALL,
    lambda seed, _variant: Pinball(seed),
    draw,
    "← and → (or Z and /) flip  ·  hold ↓ or Enter to pull the plunger, let go to launch"
    "  ·  ↑ nudges (not too often)",
    ready="Hold ↓ or Enter to pull the plunger, then let go",
    keys=KEYS,
    waiting=waiting,
    banner_at=NOTE_Y,
)
