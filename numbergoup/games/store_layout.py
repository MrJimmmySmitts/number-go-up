"""Where everything sits in the Storefront, in the shop's own units (no toolkit).

A layout is a value, so the same day can be played on a wide screen or an
upright one: the game reads clicks from its layout, and the drawing draws it.
:data:`WIDE`, for the computer, puts the four shelves along the top, the queue
along the bottom with the door beside it, and the deal to the right. :data:`TALL`,
for an upright phone, stacks the shelves, the counter, the deal (its buttons
made big for a thumb), the queue and the status lines, and leaves the door out.
"""

from __future__ import annotations

from dataclasses import dataclass

SPOTS = 5  # places in the queue


@dataclass(frozen=True)
class Box:
    """A rectangle of the shop, in its units."""

    left: float
    top: float
    width: float
    height: float

    def holds(self, x: float, y: float) -> bool:
        """Return whether (``x``, ``y``) is inside."""
        return self.left <= x <= self.left + self.width and self.top <= y <= self.top + self.height

    @property
    def middle(self) -> tuple[float, float]:
        """Return its middle point."""
        return self.left + self.width / 2, self.top + self.height / 2


@dataclass(frozen=True)
class StoreLayout:
    """The shop's size, and the place of each of its parts."""

    width: float
    height: float
    shelves: tuple[Box, ...]  # left to right, one a good
    orders: tuple[Box, ...]  # each shelf's Order button
    counter: Box
    deal: Box  # what the front customer wants, and the buttons
    haggle: Box
    away: Box
    spots: tuple[Box, ...]  # the queue, from the front
    rule: float  # how far down the line over the status sits
    till: tuple[float, float]  # the middle of each part of the status
    stars: tuple[float, float]
    note: tuple[float, float]
    clock: tuple[float, float]
    closed: Box  # the day's summary, once it's shut (over the queue)
    banner_at: float  # how far down a note over the game sits (on the shop floor)
    door: Box | None = None
    touch: bool = False  # played by touch (says "tap" rather than "Enter")


def _wide() -> StoreLayout:
    width, height = 32.0, 20.0
    pitch, shelf = 7.6, 7.0
    shelves = tuple(Box(1.0 + i * pitch, 1.0, shelf, 5.6) for i in range(4))
    status = 19.0
    return StoreLayout(
        width,
        height,
        shelves,
        tuple(Box(box.left + 0.6, 7.0, box.width - 1.2, 1.4) for box in shelves),
        counter=Box(1.0, 9.3, 20.0, 0.8),
        deal=Box(22.4, 9.0, 8.6, 4.6),
        haggle=Box(22.7, 11.7, 3.9, 1.5),
        away=Box(26.8, 11.7, 3.9, 1.5),
        spots=tuple(Box(1.5 + i * 4.1, 11.0, 3.4, 5.4) for i in range(SPOTS)),
        rule=status - 0.9,
        till=(3.6, status),
        stars=(8.4, status),
        note=(width / 2 + 1.5, status),
        clock=(width - 3.6, status),
        closed=Box(1.2, 10.9, 20.0, 6.6),
        banner_at=13.7,
        door=Box(25.0, 14.3, 6.0, 3.6),
    )


def _tall() -> StoreLayout:
    width, height = 20.0, 24.0
    pitch, shelf = 4.75, 4.4
    shelves = tuple(Box(0.6 + i * pitch, 0.8, shelf, 5.4) for i in range(4))
    deal = Box(0.6, 9.4, 18.8, 4.6)
    button = (deal.top + 2.6, 1.7)  # top, height
    status = 21.9
    return StoreLayout(
        width,
        height,
        shelves,
        tuple(Box(box.left + 0.2, 6.5, box.width - 0.4, 1.7) for box in shelves),
        counter=Box(0.6, 8.5, 18.8, 0.6),
        deal=deal,
        haggle=Box(1.4, button[0], 8.2, button[1]),
        away=Box(10.4, button[0], 8.2, button[1]),
        spots=tuple(Box(0.8 + i * 3.8, 14.6, 3.4, 5.4) for i in range(SPOTS)),
        rule=status - 0.9,
        till=(3.4, status),
        stars=(10.0, status),
        note=(10.0, status + 1.2),
        clock=(16.4, status),
        closed=Box(0.8, 14.3, 18.4, 6.0),
        banner_at=17.3,
        touch=True,
    )


WIDE = _wide()
"""The computer's layout: shelves along the top, the deal to the right, the door."""
TALL = _tall()
"""The upright phone's layout: everything stacked, the door left out."""
