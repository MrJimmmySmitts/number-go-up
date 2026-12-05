"""Snake's colours, from the theme and the cosmetics worn (no toolkit).

A cosmetic is a placeholder until artists draw it: its colour takes the place of
the theme's in its slot. The board's colour is softened into the theme's
surface, so the cells can still be counted and everything on them read.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import pairwise

from arcadekit.vector import Vec
from sketchkit.palette import Palette, mix
from sketchkit.sketch import Sketch

from numbergoup.games.prizes.catalogue import Cosmetic, Slot

TRAIL_WIDTH = 0.18  # the trail along the body, in cells
BOARD_SOFTENING = 0.65  # how much of the theme's surface a worn board keeps


@dataclass(frozen=True)
class SnakeLook:
    """The colours Snake is drawn in (``trail``: ``None`` for none)."""

    body: str
    head: str
    apple: str
    board: str
    trail: str | None
    crash: str


def look_of(worn: Mapping[Slot, Cosmetic], colours: Palette) -> SnakeLook:
    """Return Snake's colours: the theme's, with each worn cosmetic's in its slot."""

    def colour(slot: Slot, plain: str) -> str:
        return worn[slot].colour if slot in worn else plain

    board = mix(colours.surface, colours.track, 0.5)
    if Slot.BOARD in worn:
        board = mix(worn[Slot.BOARD].colour, colours.surface, BOARD_SOFTENING)
    return SnakeLook(
        body=colour(Slot.BODY, mix(colours.primary, colours.surface, 0.25)),
        head=colour(Slot.HEAD, colours.primary),
        apple=colour(Slot.APPLE, colours.red),
        board=board,
        trail=worn[Slot.TRAIL].colour if Slot.TRAIL in worn else None,
        crash=colour(Slot.CRASH, colours.red),
    )


def draw_trail(sketch: Sketch, cells: Iterable[tuple[int, int]], top: float, colour: str) -> None:
    """Draw a line through the middles of the snake's ``cells`` (the board ``top`` down)."""
    centres = [Vec(x + 0.5, top + y + 0.5) for x, y in cells]
    width = sketch.pixels(TRAIL_WIDTH)
    for a, b in pairwise(centres):
        sketch.line(a, b, colour=colour, width=width)
