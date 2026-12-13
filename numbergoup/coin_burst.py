"""A burst of coins, shared by both UIs: the coin's picture and where each coin flies (no toolkit).

Coins spring up out of the thing done, spread, fall back under their own weight
and fade, each turning over as it goes. :func:`coin_paths` deals their paths from a
seeded generator, so a burst of a given size looks the same each time, and
:func:`place` says where a coin is ``t`` of the way through (0 to 1), in pixels
from where it started. The picture is pixel art, drawn at whole multiples of its
:data:`COIN_SIZE` with no smoothing.

A burst is movement, so it runs only at Full Animations (:func:`~numbergoup.motion.moves`);
how many coins burst comes from :class:`~numbergoup.wording.moments.Coins`.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import cache
from importlib import resources

from numbergoup.motion import LONG_MS

COIN_FILE = "coin.png"
COIN_SIZE = 32
"""The coin picture's width and height, in pixels."""
BURST_MS = 2 * LONG_MS
"""How long a burst lasts: a reward moment, twice the token so the coins can land."""
FADE_FROM = 0.6
"""How far through the burst the coins start to fade."""
SHOWER_AT = 20
"""From this many coins on, a burst reaches twice as far."""
RISE = 3.0
FALL = 3.4
"""The parabola a coin flies: up at ``RISE``, pulled back down by ``FALL``."""
PEAK = RISE / (2 * FALL)
"""How far through a burst its coins are highest (where the parabola turns)."""


@dataclass(frozen=True)
class CoinPath:
    """One coin's flight, as multiples of the burst's reach: across, up, and its turns."""

    across: float
    up: float
    turns: float


@dataclass(frozen=True)
class CoinAt:
    """Where a coin is: its offset in pixels, how wide it shows (turning), and opacity."""

    x: float
    y: float
    width: float
    opacity: float


def reach(count: int) -> float:
    """Return how far, in pixels, a burst of ``count`` coins reaches."""
    return float(COIN_SIZE * (8 if count >= SHOWER_AT else 4))


def coin_paths(count: int) -> list[CoinPath]:
    """Return ``count`` coins' paths, the same each time for the same ``count``."""
    dealt = random.Random(count)  # noqa: S311 - decoration, not security  # nosec B311
    return [
        CoinPath(
            across=(2 * dealt.random() - 1) * 0.9,
            up=0.8 + 0.5 * dealt.random(),
            turns=1 + 2 * dealt.random(),
        )
        for _ in range(count)
    ]


def place(path: CoinPath, t: float, distance: float) -> CoinAt:
    """Return where ``path``'s coin is ``t`` (0 to 1) through a burst reaching ``distance``.

    It spreads sideways quickly, then slows, while it rises and falls in a parabola
    (up, then back past where it started); its width follows a turning coin's,
    never thinner than a quarter.
    """
    t = min(max(t, 0.0), 1.0)
    x = path.across * distance * (1 - (1 - t) ** 2)
    y = distance * path.up * (-RISE * t + FALL * t * t)
    width = COIN_SIZE * max(0.25, abs(math.cos(math.pi * path.turns * t)))
    opacity = 1.0 if t <= FADE_FROM else max(0.0, (1 - t) / (1 - FADE_FROM))
    return CoinAt(x, y, width, opacity)


@cache
def coin_png() -> bytes:
    """Return the coin picture (PNG, :data:`COIN_SIZE` square)."""
    return resources.files("numbergoup").joinpath("data", COIN_FILE).read_bytes()
