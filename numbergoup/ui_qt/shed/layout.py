"""Where everything sits in the Garden Shed, in the shed's own units (no toolkit).

The user's wireframe: seven stands in an arc (from the left, round over the top,
to the right) and a wide Supplies bench along the bottom middle. The space
inside the arc says what's selected and what's in hand.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from numbergoup.games.shed.crops import Crop, Nutrient
from numbergoup.games.shed.shed import FEED, PLANT, SOIL, SPRAY, STATIONS, WATER, WEED, Act

WIDTH = 34.0
HEIGHT = 26.0
ARC_CENTRE = (17.0, 18.0)
ARC_REACH = (13.0, 12.5)  # across and up
STAND = (4.6, 6.0)  # each stand's width and height
BENCH = (7.0, 20.2, 20.0, 5.4)  # left, top, width, height
SLOT_GAP = 0.2
SLOT_TOP = 1.0  # below the bench's top, under its name
INFO = (17.0, 12.0)  # the top middle of the space inside the arc


@dataclass(frozen=True)
class Rect:
    """A rectangle: left, top, width, height."""

    left: float
    top: float
    width: float
    height: float

    def holds(self, x: float, y: float) -> bool:
        """Return whether (``x``, ``y``) is inside it."""
        return self.left <= x <= self.left + self.width and self.top <= y <= self.top + self.height


def stand(index: int) -> Rect:
    """Return stand ``index``'s place: 0 on the left, round the arc to the right."""
    angle = math.pi * (1 - index / (STATIONS - 1))
    x = ARC_CENTRE[0] + ARC_REACH[0] * math.cos(angle)
    y = ARC_CENTRE[1] - ARC_REACH[1] * math.sin(angle)
    width, height = STAND
    return Rect(x - width / 2, y - height / 2, width, height)


@dataclass(frozen=True)
class Tool:
    """Something on the Supplies bench: what it's called, and what it does to a pot."""

    key: str
    label: str
    action: str
    crop: Crop | None = None
    nutrient: Nutrient | None = None

    def act(self, station: int) -> Act:
        """Return using it on ``station``."""
        return Act(self.action, station, self.crop, self.nutrient)


TOOLS: tuple[Tool, ...] = (
    *(Tool(crop.key, f"{crop.label} seeds", PLANT, crop=crop) for crop in Crop),
    Tool("soil", "Fresh soil", SOIL),
    Tool("water", "Water", WATER),
    *(Tool(n.key, f"{n.letter} feed", FEED, nutrient=n) for n in Nutrient),
    Tool("weed", "Pull weeds", WEED),
    Tool("spray", "Bug spray", SPRAY),
)


def bench() -> Rect:
    """Return the Supplies bench's place."""
    return Rect(*BENCH)


def slot(index: int) -> Rect:
    """Return the place of the bench's ``index``th supply."""
    left, top, width, height = BENCH
    each = (width - SLOT_GAP * (len(TOOLS) + 1)) / len(TOOLS)
    return Rect(
        left + SLOT_GAP + index * (each + SLOT_GAP),
        top + SLOT_TOP,
        each,
        height - SLOT_TOP - SLOT_GAP,
    )


def stand_at(x: float, y: float) -> int | None:
    """Return the stand at (``x``, ``y``), if there's one there."""
    return next((i for i in range(STATIONS) if stand(i).holds(x, y)), None)


def tool_at(x: float, y: float) -> Tool | None:
    """Return the supply at (``x``, ``y``), if there's one there."""
    return next((tool for i, tool in enumerate(TOOLS) if slot(i).holds(x, y)), None)
