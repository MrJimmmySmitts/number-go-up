"""The Forge: Might's game, an active timing one (no toolkit).

A marker sweeps back and forth along the anvil; strike while it's in the
glowing band. A piece takes :data:`STRIKES` strikes: a hit in the band scores
one, a hit in its bright centre two. The total sets the piece's
:class:`Quality`, and the quality and the :class:`Metal` set how many
**fittings** it makes. Fittings pay for the Taproom's upgrades
(:mod:`numbergoup.games.upgrades`).

Playing is free and unlimited, but only :func:`daily_pieces` pieces a day are
kept; rounds after that are practice.

**Might level** widens the band (:func:`band_width`), keeps more pieces a day
and unlocks harder metals, whose marker moves faster but which make more
fittings.

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``forge`` - ``metal`` and ``quality`` (their keys): a piece made.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from numbergoup.games.ledger import Entry

GAME = "forge"
FORGE = "forge"

STRIKES = 5
MISS, HIT, SWEET = 0, 1, 2  # what a strike scores
BASE_BAND = 0.12  # the band's share of the anvil at Might level 1
BAND_PER_LEVEL = 0.01
WIDEST_BAND = 0.30
SWEET_SHARE = 1 / 3  # the bright centre's share of the band
FIRST_PIECES = 3  # pieces kept a day at Might level 1
MIGHT_LEVELS_PER_PIECE = 3  # one more a day every this many Might levels
MOST_PIECES = 10


class Metal(Enum):
    """A metal: (key, name, Might level needed, sweeps a second, fittings per piece)."""

    IRON = ("iron", "Iron", 1, 0.6, 1)
    STEEL = ("steel", "Steel", 5, 0.85, 2)
    MITHRIL = ("mithril", "Mithril", 10, 1.1, 4)

    def __init__(self, key: str, label: str, might: int, speed: float, worth: int) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.might = might
        self.speed = speed
        self.worth = worth

    @classmethod
    def from_key(cls, key: object) -> Metal | None:
        """Return the metal stored as ``key``, or ``None``."""
        return next((metal for metal in cls if metal.key == key), None)


class Quality(Enum):
    """How well a piece came out: (key, name, score needed, fittings multiplier)."""

    ROUGH = ("rough", "Rough", 3, 1)
    FINE = ("fine", "Fine", 6, 2)
    MASTERWORK = ("masterwork", "Masterwork", 9, 3)

    def __init__(self, key: str, label: str, score: int, multiplier: int) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.score = score
        self.multiplier = multiplier

    @classmethod
    def from_key(cls, key: object) -> Quality | None:
        """Return the quality stored as ``key``, or ``None``."""
        return next((quality for quality in cls if quality.key == key), None)


def quality_for(score: int) -> Quality | None:
    """Return the quality a round's ``score`` makes, or ``None`` if the piece is spoiled."""
    made = [quality for quality in Quality if score >= quality.score]
    return made[-1] if made else None


def fittings_for(metal: Metal, quality: Quality) -> int:
    """Return how many fittings a piece of ``metal`` at ``quality`` makes."""
    return metal.worth * quality.multiplier


def band_width(might_level: int) -> float:
    """Return the band's share of the anvil (0 to 1) at ``might_level``."""
    return min(WIDEST_BAND, BASE_BAND + BAND_PER_LEVEL * max(might_level - 1, 0))


def daily_pieces(might_level: int) -> int:
    """Return how many pieces a day are kept at ``might_level``."""
    return min(MOST_PIECES, FIRST_PIECES + might_level // MIGHT_LEVELS_PER_PIECE)


def marker_at(seconds: float, metal: Metal) -> float:
    """Return where the marker is (0 to 1) ``seconds`` into a sweep for ``metal``."""
    travelled = (seconds * metal.speed) % 2.0
    return travelled if travelled <= 1.0 else 2.0 - travelled


def strike_score(position: float, centre: float, width: float) -> int:
    """Return what a strike at ``position`` scores against a band at ``centre``."""
    off = abs(position - centre)
    if off <= width * SWEET_SHARE / 2:
        return SWEET
    return HIT if off <= width / 2 else MISS


@dataclass
class Round:
    """One piece being made: the band moves after every strike."""

    metal: Metal
    width: float
    rng: random.Random = field(default_factory=random.Random)
    scores: list[int] = field(default_factory=list)
    centre: float = 0.5

    def __post_init__(self) -> None:
        """Put the band somewhere to start."""
        self.centre = self._new_centre()

    def _new_centre(self) -> float:
        half = self.width / 2
        return self.rng.uniform(half, 1 - half)

    @property
    def done(self) -> bool:
        """Return whether every strike has been made."""
        return len(self.scores) >= STRIKES

    @property
    def score(self) -> int:
        """Return the score so far."""
        return sum(self.scores)

    @property
    def quality(self) -> Quality | None:
        """Return the quality the score so far makes."""
        return quality_for(self.score)

    def strike(self, position: float) -> int:
        """Strike at ``position``; return what it scored (the band then moves)."""
        if self.done:
            return MISS
        scored = strike_score(position, self.centre, self.width)
        self.scores.append(scored)
        self.centre = self._new_centre()
        return scored


@dataclass(frozen=True)
class Piece:
    """A piece kept from the Forge."""

    metal: Metal
    quality: Quality
    at: datetime

    @property
    def fittings(self) -> int:
        """Return how many fittings it made."""
        return fittings_for(self.metal, self.quality)


@dataclass(frozen=True)
class Forge:
    """The Forge as its ledger entries make it."""

    pieces: tuple[Piece, ...]

    @property
    def fittings_made(self) -> int:
        """Return every fitting ever made."""
        return sum(piece.fittings for piece in self.pieces)

    def made_on(self, day: date) -> int:
        """Return how many pieces were kept on ``day`` (in local time)."""
        return sum(1 for piece in self.pieces if piece.at.astimezone().date() == day)


def build(entries: list[Entry]) -> Forge:
    """Work out the Forge from its ledger ``entries`` (any order, any device)."""
    pieces = []
    for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order):
        metal = Metal.from_key(entry.data.get("metal"))
        quality = Quality.from_key(entry.data.get("quality"))
        if entry.action == FORGE and metal is not None and quality is not None:
            pieces.append(Piece(metal, quality, entry.at))
    return Forge(tuple(pieces))


def why_not_keep(forge: Forge, metal: Metal, might_level: int, day: date) -> str | None:
    """Return why a piece of ``metal`` can't be kept on ``day``, or ``None`` if it can."""
    if might_level < metal.might:
        return f"{metal.label} needs Might level {metal.might}."
    if forge.made_on(day) >= daily_pieces(might_level):
        return "Today's pieces are made: rounds are practice until tomorrow."
    return None
