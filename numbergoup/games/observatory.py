"""The Observatory: Spirit's game, calm star-joining (no toolkit).

Each :class:`Constellation` is a few stars and the lines between them, hidden
in a patch of sky among other stars. A faint sketch shows its shape: join two
stars and the line stays lit if it belongs, or fades if it doesn't. There's no
timer and no way to fail; it's finished when every line is drawn.

**Spirit level** reveals more of the sky (more constellations). One new
constellation can be charted a night (local day); charted ones can be traced
again any time, just for the calm of it.

Each charted constellation gives the Taproom a lasting **blessing**: a little
more coin an hour, or takings that pile up for longer. See
:func:`blessing_rate` and :func:`blessing_hours`.

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``chart`` - ``constellation`` (its key): a constellation charted (the first counts).
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from numbergoup.games.ledger import Entry

GAME = "observatory"
CHART = "chart"

CHARTS_A_NIGHT = 1
FIELD_STARS = 14  # other stars in each patch of sky
FIELD_GAP = 0.08  # how close a field star may come to a constellation's star
LINE_GAP = 0.05  # and to one of its lines, so no line runs through a stray star
EDGE = 0.06  # stars keep this far from the sky's edges

Point = tuple[float, float]  # (x, y), each 0 to 1, y downwards
Line = tuple[int, int]  # two stars of a constellation, by index


class Constellation(Enum):
    """A constellation: (key, name, Spirit level, coin an hour, hours to fill, stars, lines).

    The blessing is the coin an hour it adds to the takings and the hours it adds to their cap.
    """

    TANKARD = (
        "tankard", "The Tankard", 1, 0.5, 0,
        ((0.30, 0.30), (0.60, 0.30), (0.62, 0.75), (0.32, 0.75), (0.78, 0.40), (0.78, 0.64)),
        ((0, 1), (1, 2), (2, 3), (3, 0), (1, 4), (4, 5), (5, 2)),
    )  # fmt: skip
    LANTERN = (
        "lantern", "The Lantern", 1, 0.0, 1,
        ((0.50, 0.14), (0.38, 0.30), (0.62, 0.30), (0.36, 0.70), (0.64, 0.70), (0.50, 0.84)),
        ((0, 1), (0, 2), (1, 2), (1, 3), (2, 4), (3, 4), (3, 5), (4, 5)),
    )  # fmt: skip
    KEY = (
        "key", "The Key", 3, 0.5, 0,
        ((0.18, 0.42), (0.28, 0.30), (0.38, 0.42), (0.28, 0.54), (0.84, 0.42), (0.84, 0.56),
         (0.68, 0.42), (0.68, 0.58)),
        ((0, 1), (1, 2), (2, 3), (3, 0), (2, 6), (6, 4), (6, 7), (4, 5)),
    )  # fmt: skip
    HARP = (
        "harp", "The Harp", 5, 0.0, 1,
        ((0.30, 0.18), (0.30, 0.82), (0.72, 0.82), (0.62, 0.46), (0.46, 0.26)),
        ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0)),
    )  # fmt: skip
    FOX = (
        "fox", "The Fox", 7, 1.0, 0,
        ((0.20, 0.24), (0.32, 0.38), (0.44, 0.24), (0.32, 0.54), (0.60, 0.56), (0.86, 0.34),
         (0.54, 0.82), (0.72, 0.80)),
        ((0, 1), (1, 2), (1, 3), (3, 4), (4, 5), (4, 6), (4, 7)),
    )  # fmt: skip
    SHIP = (
        "ship", "The Ship", 9, 0.0, 2,
        ((0.18, 0.64), (0.82, 0.64), (0.70, 0.82), (0.30, 0.82), (0.50, 0.64), (0.50, 0.16),
         (0.74, 0.52)),
        ((0, 4), (4, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 4)),
    )  # fmt: skip
    CROWN = (
        "crown", "The Crown", 11, 1.5, 0,
        ((0.18, 0.72), (0.82, 0.72), (0.82, 0.30), (0.66, 0.50), (0.50, 0.24), (0.34, 0.50),
         (0.18, 0.30)),
        ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 0)),
    )  # fmt: skip
    OWL = (
        "owl", "The Owl", 13, 0.0, 2,
        ((0.34, 0.26), (0.66, 0.26), (0.50, 0.42), (0.28, 0.62), (0.72, 0.62), (0.50, 0.86)),
        ((0, 2), (1, 2), (0, 3), (1, 4), (3, 5), (4, 5), (2, 5)),
    )  # fmt: skip
    DRAGON = (
        "dragon", "The Dragon", 15, 2.0, 0,
        ((0.14, 0.30), (0.26, 0.42), (0.40, 0.30), (0.55, 0.52), (0.70, 0.40), (0.86, 0.62),
         (0.44, 0.12), (0.62, 0.20)),
        ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (2, 6), (6, 7), (7, 3)),
    )  # fmt: skip

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self,
        key: str,
        label: str,
        spirit: int,
        rate: float,
        hours: int,
        stars: tuple[Point, ...],
        lines: tuple[Line, ...],
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.spirit = spirit
        self.rate = rate
        self.hours = hours
        self.stars = stars
        self.lines = lines

    @classmethod
    def from_key(cls, key: object) -> Constellation | None:
        """Return the constellation stored as ``key``, or ``None``."""
        return next((c for c in cls if c.key == key), None)

    @property
    def blessing(self) -> str:
        """Return what charting it does for the Taproom, such as ``+1 coin an hour``."""
        if self.rate:
            return f"+{self.rate:g} coin an hour"
        return f"takings pile up for {self.hours} more hour{'' if self.hours == 1 else 's'}"


def blessing_rate(charted: Iterable[Constellation]) -> float:
    """Return the coin an hour ``charted`` constellations add (before the tier's multiplier)."""
    return sum(constellation.rate for constellation in charted)


def blessing_hours(charted: Iterable[Constellation]) -> int:
    """Return the hours ``charted`` constellations add to the takings' cap."""
    return sum(constellation.hours for constellation in charted)


def sky_for(constellation: Constellation) -> tuple[Point, ...]:
    """Return the patch of sky ``constellation`` hides in: its stars first, then the others.

    The other stars are scattered the same way every time (seeded by the constellation),
    never too close to the constellation's own stars or lines.
    """
    rng = random.Random(constellation.key)  # noqa: S311 - where stars sit, not a secret
    figure = constellation.stars
    segments = [(figure[a], figure[b]) for a, b in constellation.lines]
    stars = list(figure)
    while len(stars) < len(figure) + FIELD_STARS:
        candidate = (rng.uniform(EDGE, 1 - EDGE), rng.uniform(EDGE, 1 - EDGE))
        if all(_distance(candidate, star) >= FIELD_GAP for star in stars) and all(
            _to_segment(candidate, a, b) >= LINE_GAP for a, b in segments
        ):
            stars.append(candidate)
    return tuple(stars)


def _distance(a: Point, b: Point) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)


def _to_segment(point: Point, a: Point, b: Point) -> float:
    """Return how far ``point`` is from the line segment between ``a`` and ``b``."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    along = ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx * dx + dy * dy)
    nearest = min(max(along, 0.0), 1.0)
    return _distance(point, (a[0] + nearest * dx, a[1] + nearest * dy))


def line(a: int, b: int) -> Line:
    """Return the line between stars ``a`` and ``b``, the same whichever way it's drawn."""
    return (a, b) if a < b else (b, a)


@dataclass
class Tracing:
    """A constellation being traced: the lines drawn so far."""

    constellation: Constellation
    drawn: set[Line] = field(default_factory=set)

    @property
    def needed(self) -> frozenset[Line]:
        """Return every line the constellation has."""
        return frozenset(line(a, b) for a, b in self.constellation.lines)

    @property
    def done(self) -> bool:
        """Return whether every line is drawn."""
        return self.drawn >= self.needed

    def join(self, a: int, b: int) -> bool:
        """Join stars ``a`` and ``b``; return whether the line belongs (and so stays lit)."""
        joined = line(a, b)
        if joined not in self.needed:
            return False
        self.drawn.add(joined)
        return True


@dataclass(frozen=True)
class Observatory:
    """The Observatory as its ledger entries make it."""

    charted: dict[Constellation, datetime] = field(default_factory=dict)  # each, and when

    @property
    def rate(self) -> float:
        """Return the coin an hour the charted constellations add."""
        return blessing_rate(self.charted)

    @property
    def hours(self) -> int:
        """Return the hours the charted constellations add to the takings' cap."""
        return blessing_hours(self.charted)

    def charted_on(self, day: date) -> int:
        """Return how many constellations were charted on ``day`` (in local time)."""
        return sum(1 for at in self.charted.values() if at.astimezone().date() == day)


def build(entries: list[Entry]) -> Observatory:
    """Work out the Observatory from its ledger ``entries`` (any order, any device)."""
    charted: dict[Constellation, datetime] = {}
    for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order):
        constellation = Constellation.from_key(entry.data.get("constellation"))
        if entry.action == CHART and constellation is not None and constellation not in charted:
            charted[constellation] = entry.at
    return Observatory(charted)


def why_not_chart(
    observatory: Observatory, constellation: Constellation, spirit_level: int, day: date
) -> str | None:
    """Return why ``constellation`` can't be charted on ``day``, or ``None`` if it can."""
    if spirit_level < constellation.spirit:
        return f"{constellation.label} shows at Spirit level {constellation.spirit}."
    if constellation in observatory.charted:
        return f"{constellation.label} is already in the star chart."
    if observatory.charted_on(day) >= CHARTS_A_NIGHT:
        return "Tonight's constellation is charted: the next can be charted tomorrow."
    return None
