"""The Garden: Vigour's game, a pure idle one (no toolkit).

Plant a seed in an empty plot; it grows in real time and waits, ready, until
it's harvested. Nothing wilts. Each harvest stocks the Taproom's kitchen,
raising the takings for a while (:func:`kitchen_bonus`).

**Vigour level** opens more plots (:func:`plot_count`), makes everything grow
faster (:func:`grow_time`) and unlocks rarer seeds.

Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``plant`` - ``plot`` (a number) and ``seed`` (its key); it counts only if the
  plot was empty then (the first of two devices' plantings wins);
* ``harvest`` - ``plot``; it counts only if something was growing there.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from numbergoup.games.ledger import Entry

GAME = "garden"
PLANT = "plant"
HARVEST = "harvest"

MAX_PLOTS = 12
FIRST_PLOTS = 2
VIGOUR_LEVELS_PER_PLOT = 2  # one more plot every this many Vigour levels
GROWTH_PER_LEVEL = 0.97  # each Vigour level grows things this much faster
FASTEST_GROWTH = 0.5  # but never more than twice as fast
KITCHEN_CAP = 1.0  # the kitchen can at most double the takings


class Seed(Enum):
    """A seed: (key, name, Vigour level needed, hours to grow, kitchen boost, boost hours)."""

    MINT = ("mint", "Mint", 1, 3.0, 0.10, 12.0)
    LAVENDER = ("lavender", "Lavender", 5, 8.0, 0.25, 24.0)
    MOONPETAL = ("moonpetal", "Moonpetal", 10, 24.0, 0.50, 48.0)

    def __init__(  # noqa: PLR0917 - an Enum member's value arrives as positional arguments
        self, key: str, label: str, vigour: int, hours: float, boost: float, boost_hours: float
    ) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.vigour = vigour
        self.hours = hours
        self.boost = boost
        self.boost_hours = boost_hours

    @classmethod
    def from_key(cls, key: object) -> Seed | None:
        """Return the seed stored as ``key``, or ``None``."""
        return next((seed for seed in cls if seed.key == key), None)


def plot_count(vigour_level: int) -> int:
    """Return how many plots are open at ``vigour_level``."""
    return min(MAX_PLOTS, FIRST_PLOTS + vigour_level // VIGOUR_LEVELS_PER_PLOT)


def vigour_level_for_plot(plot: int) -> int:
    """Return the Vigour level that opens plot number ``plot`` (counting from 0)."""
    return max(0, (plot + 1 - FIRST_PLOTS) * VIGOUR_LEVELS_PER_PLOT)


def grow_time(seed: Seed, vigour_level: int) -> timedelta:
    """Return how long ``seed`` takes to grow at ``vigour_level``."""
    factor = max(FASTEST_GROWTH, GROWTH_PER_LEVEL ** max(vigour_level - 1, 0))
    return timedelta(hours=seed.hours * factor)


@dataclass(frozen=True)
class Planting:
    """A seed growing in a plot."""

    plot: int
    seed: Seed
    planted: datetime

    def ready_at(self, vigour_level: int) -> datetime:
        """Return when it's ready to harvest."""
        return self.planted + grow_time(self.seed, vigour_level)

    def progress(self, now: datetime, vigour_level: int) -> float:
        """Return how far it has grown, 0 to 1."""
        total = grow_time(self.seed, vigour_level)
        return min(max((now - self.planted) / total, 0.0), 1.0) if total else 1.0


@dataclass(frozen=True)
class Harvested:
    """A harvest, which stocks the kitchen for a while."""

    seed: Seed
    at: datetime


@dataclass(frozen=True)
class Garden:
    """The Garden as its ledger entries make it."""

    growing: dict[int, Planting]  # plot -> what's growing there
    harvests: tuple[Harvested, ...]

    def kitchen_bonus(self, now: datetime) -> float:
        """Return how much the kitchen raises the takings now (0.25 is a quarter more)."""
        return kitchen_bonus(self.harvests, now)


def kitchen_bonus(harvests: tuple[Harvested, ...], now: datetime) -> float:
    """Return the takings boost from ``harvests`` still fresh at ``now``, up to the cap."""
    fresh = sum(
        h.seed.boost for h in harvests if h.at <= now < h.at + timedelta(hours=h.seed.boost_hours)
    )
    return min(fresh, KITCHEN_CAP)


def _plot(entry: Entry) -> int | None:
    plot = entry.data.get("plot")
    return plot if isinstance(plot, int) and 0 <= plot < MAX_PLOTS else None


def build(entries: list[Entry]) -> Garden:
    """Work out the Garden from its ledger ``entries`` (any order, any device)."""
    growing: dict[int, Planting] = {}
    harvests: list[Harvested] = []
    for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order):
        plot = _plot(entry)
        if plot is None:
            continue
        if entry.action == PLANT:
            seed = Seed.from_key(entry.data.get("seed"))
            if seed is not None and plot not in growing:
                growing[plot] = Planting(plot, seed, entry.at)
        elif entry.action == HARVEST and plot in growing:
            harvests.append(Harvested(growing.pop(plot).seed, entry.at))
    return Garden(growing, tuple(harvests))


def why_not_plant(garden: Garden, plot: int, seed: Seed, vigour_level: int) -> str | None:
    """Return why ``seed`` can't be planted in ``plot`` now, or ``None`` if it can."""
    if not 0 <= plot < plot_count(vigour_level):
        return f"That plot opens at Vigour level {vigour_level_for_plot(plot)}."
    if plot in garden.growing:
        return "Something is already growing there."
    if vigour_level < seed.vigour:
        return f"{seed.label} needs Vigour level {seed.vigour}."
    return None


def why_not_harvest(garden: Garden, plot: int, now: datetime, vigour_level: int) -> str | None:
    """Return why ``plot`` can't be harvested now, or ``None`` if it can."""
    planting = garden.growing.get(plot)
    if planting is None:
        return "Nothing is growing there."
    if now < planting.ready_at(vigour_level):
        return f"The {planting.seed.label.lower()} isn't ready yet."
    return None
