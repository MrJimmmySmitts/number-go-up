"""One pot on its stand in the Garden Shed: its soil, its plant, and the pests in it.

Time is in hours (a float). A plant grows while it's healthy, drinking its
water and using up its soil's nutrients as it goes. Its **health** is the
weakest of its water, its three nutrients, its weeds and its bugs, and it sets
how fast it grows: full speed when healthy, slowing to a stop as health falls
to :data:`STOPS_AT`. A plant never dies: looked after again, it grows again
at once. A ripe plant waits, as long as it takes, to be harvested.

Weeds come up in any soil a few hours after it was last cleared, and bugs on a
plant a few hours after it was potted or last sprayed; both grow until the pot
is full of them. (The shed spreads them to neighbouring pots:
:mod:`numbergoup.games.shed.shed`.)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from numbergoup.games.shed.crops import Crop, Nutrient

STOPS_AT = 0.3  # health at which growth stops
WATER_HOURS = 5.0  # a full pot dries out in this long, while its plant grows
DRY = 0.15  # below this much water a plant starts to suffer
HUNGRY = 0.2  # ... and below this much of a nutrient
FEED = 0.5  # how much a feed adds
WEED_RATE = 0.15  # weeds a pot gains an hour (full in under 7 hours)
BUG_RATE = 0.12
WEED_HARM = 0.6  # how much a pot full of weeds takes off health
BUG_HARM = 0.7
WEEDS_AFTER = (3.0, 8.0)  # hours until weeds come up, at the soonest and latest
BUGS_AFTER = (5.0, 12.0)
SPRAY_HOURS = 6.0  # a spray keeps bugs off this long (as well as clearing them)
NEVER = math.inf
NEAR = 1e-9  # closer than this counts as there (sums of small steps drift)


def _fraction(value: float, of: float) -> float:
    return max(0.0, min(1.0, value / of))


@dataclass
class Pot:
    """One pot: empty (no soil) to begin with."""

    soil: bool = False
    crop: Crop | None = None
    growth: float = 0.0  # 0 (a seed) to 1 (ripe)
    water: float = 0.0
    nutrients: dict[Nutrient, float] = field(default_factory=lambda: dict.fromkeys(Nutrient, 0.0))
    weeds: float = 0.0
    bugs: float = 0.0
    weeds_due: float = NEVER  # when weeds come up (hours)
    bugs_due: float = NEVER

    # ----- what the UI reads -----

    @property
    def ripe(self) -> bool:
        """Return whether its plant is ready to harvest."""
        return self.crop is not None and self.growth >= 1.0 - NEAR

    @property
    def growing(self) -> bool:
        """Return whether it has a plant that isn't ripe yet."""
        return self.crop is not None and not self.ripe

    def factors(self) -> dict[str, float]:
        """Return each thing health depends on, 0 (as bad as it gets) to 1 (fine)."""
        found = {"water": _fraction(self.water, DRY)}
        for nutrient in Nutrient:
            found[nutrient.label] = _fraction(self.nutrients[nutrient], HUNGRY)
        found["weeds"] = 1 - WEED_HARM * self.weeds
        found["bugs"] = 1 - BUG_HARM * self.bugs
        return found

    def health(self) -> float:
        """Return its plant's health, 0 to 1: the weakest of what it depends on."""
        return min(self.factors().values())

    def needs(self) -> list[str]:
        """Return what's holding its plant back, worst first (empty if nothing is)."""
        found = [(value, name) for name, value in self.factors().items() if value < 1]
        return [name for _value, name in sorted(found)]

    def speed(self) -> float:
        """Return how fast its plant grows, 0 (stopped) to 1 (full speed)."""
        if not self.growing:
            return 0.0
        speed = _fraction(self.health() - STOPS_AT, 1 - STOPS_AT)
        return speed if speed > NEAR else 0.0

    @property
    def settled(self) -> bool:
        """Return whether nothing in it changes until someone tends it."""
        growing = self.growing and self.water > 0
        weeds_coming = self.soil and self.weeds < 1
        bugs_coming = self.crop is not None and self.bugs < 1
        return not (growing or weeds_coming or bugs_coming)

    # ----- time passing -----

    def wait(self, now: float, hours: float) -> None:
        """Let ``hours`` pass from ``now``: grow, drink, feed, and let pests in."""
        if self.growing:
            grown = min(self.speed() * hours / self.crop_hours, 1 - self.growth)
            self.growth += grown
            for nutrient, use in self._uses().items():
                self.nutrients[nutrient] = max(0.0, self.nutrients[nutrient] - use * grown)
            self.water = max(0.0, self.water - hours / WATER_HOURS)
        if self.soil:
            self.weeds = _rise(self.weeds, self.weeds_due, now, hours, WEED_RATE)
        if self.crop is not None:
            self.bugs = _rise(self.bugs, self.bugs_due, now, hours, BUG_RATE)

    @property
    def crop_hours(self) -> float:
        """Return how long its plant takes to ripen at full speed."""
        return self.crop.hours if self.crop is not None else 1.0

    def _uses(self) -> dict[Nutrient, float]:
        return self.crop.uses if self.crop is not None else {}

    # ----- tending it (the shed checks first that each makes sense) -----

    def fill(self, now: float, weeds_after: float) -> None:
        """Fill it with fresh soil: rich in every nutrient, no weeds yet, and dry."""
        self.soil = True
        self.crop = None
        self.growth = 0.0
        self.water = 0.0
        self.nutrients = dict.fromkeys(Nutrient, 1.0)
        self.weeds = 0.0
        self.bugs = 0.0
        self.weeds_due = now + weeds_after
        self.bugs_due = NEVER

    def plant(self, crop: Crop, now: float, bugs_after: float) -> None:
        """Sow ``crop`` (the soil must be there)."""
        self.crop = crop
        self.growth = 0.0
        self.bugs = 0.0
        self.bugs_due = now + bugs_after

    def give_water(self) -> None:
        """Water it to the brim."""
        self.water = 1.0

    def feed(self, nutrient: Nutrient) -> None:
        """Add some of ``nutrient``."""
        self.nutrients[nutrient] = min(1.0, self.nutrients[nutrient] + FEED)

    def pull_weeds(self, now: float, weeds_after: float) -> None:
        """Pull its weeds (more come up later)."""
        self.weeds = 0.0
        self.weeds_due = now + weeds_after

    def spray(self, now: float) -> None:
        """Clear its bugs and keep them off for a while."""
        self.bugs = 0.0
        self.bugs_due = max(self.bugs_due, now + SPRAY_HOURS)

    def harvest(self) -> Crop | None:
        """Take its ripe plant (the soil, as the plant left it, stays); return what it was."""
        crop = self.crop if self.ripe else None
        if crop is not None:
            self.crop = None
            self.growth = 0.0
            self.bugs = 0.0
            self.bugs_due = NEVER
        return crop


def _rise(level: float, due: float, now: float, hours: float, rate: float) -> float:
    """Return a pest's level after ``hours`` from ``now``, rising from ``due`` on."""
    end = now + hours
    if end <= due:
        return level
    return min(1.0, level + (end - max(now, due)) * rate)
