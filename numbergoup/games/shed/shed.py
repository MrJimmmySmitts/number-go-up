"""The Garden Shed, Vigour's game: seven pots on stands, worked out from the ledger.

Everything done in the shed is a ledger entry (game ``shed``): planting a seed,
watering, feeding a nutrient, pulling weeds, spraying bugs, harvesting and
putting in fresh soil, each with its station. The shed is never stored: it's
worked out by playing those entries through in time, letting real time pass
between them (:meth:`Shed.wait`), so two synced devices agree on it. Pests come
up at times drawn from each entry itself, so they agree on those too.

The shed runs while you're away, but nothing is lost: a neglected plant just
stops growing and waits, and weeds and bugs stop once their pots are full.
Pots that are full of weeds or bugs spread them to the stands either side.

Supplies are endless for now, except seeds: there are two of each crop to start
with, and a harvest gives two back.
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from numbergoup.games.ledger import Entry
from numbergoup.games.shed.crops import Crop, Nutrient
from numbergoup.games.shed.pot import BUGS_AFTER, NEVER, WEEDS_AFTER, Pot

GAME = "shed"
PLANT = "plant"
WATER = "water"
FEED = "feed"
WEED = "weed"
SPRAY = "spray"
HARVEST = "harvest"
SOIL = "soil"
ACTIONS = (PLANT, WATER, FEED, WEED, SPRAY, HARVEST, SOIL)

STATIONS = 7
START_SEEDS = 2
SEEDS_BACK = 2  # from each harvest
STEP_HOURS = 5 / 60  # the simulation's step (shorter just before an entry)
SPREADS_AT = 0.5  # a pot this full of weeds or bugs spreads them to its neighbours
EPOCH = datetime(2026, 1, 1, tzinfo=UTC)
WET = 0.95  # this much water (or a nutrient) is plenty: no more is needed


def hours(at: datetime) -> float:
    """Return ``at`` as hours on the shed's clock."""
    return (at - EPOCH).total_seconds() / 3600


def _draw(entry: Entry, what: str, span: tuple[float, float]) -> float:
    """Return a time from ``span`` that every device draws the same for ``entry``."""
    rng = random.Random(f"{entry.at.isoformat()}|{entry.data.get('station')}|{what}")  # noqa: S311 - a game
    return rng.uniform(*span)


@dataclass(frozen=True)
class Act:
    """Something to do at a station: an action, and the crop or nutrient it needs."""

    action: str
    station: int
    crop: Crop | None = None
    nutrient: Nutrient | None = None

    def data(self) -> dict[str, object]:
        """Return the entry's data."""
        data: dict[str, object] = {"station": self.station}
        if self.crop is not None:
            data["crop"] = self.crop.key
        if self.nutrient is not None:
            data["nutrient"] = self.nutrient.key
        return data

    @classmethod
    def of(cls, entry: Entry) -> Act | None:
        """Return the act ``entry`` records (``None`` if it can't be read)."""
        station = entry.data.get("station")
        if entry.action not in ACTIONS or not isinstance(station, int):
            return None
        return cls(
            entry.action,
            station,
            Crop.from_key(entry.data.get("crop")),
            Nutrient.from_key(entry.data.get("nutrient")),
        )


@dataclass
class Shed:
    """The shed at one moment (:attr:`clock`, in hours)."""

    pots: list[Pot] = field(default_factory=lambda: [Pot() for _ in range(STATIONS)])
    seeds: dict[Crop, int] = field(default_factory=lambda: dict.fromkeys(Crop, START_SEEDS))
    harvested: dict[Crop, int] = field(default_factory=lambda: dict.fromkeys(Crop, 0))
    clock: float = -NEVER

    @property
    def total_harvested(self) -> int:
        """Return how many crops have been harvested in all."""
        return sum(self.harvested.values())

    @property
    def growing(self) -> int:
        """Return how many pots have a plant in them."""
        return sum(1 for pot in self.pots if pot.crop is not None)

    # ----- time -----

    def wait(self, until: float) -> None:
        """Let time pass to ``until`` (hours), in small steps; skip ahead once nothing changes."""
        if self.clock == -NEVER:
            self.clock = until
            return
        while self.clock < until:
            if all(pot.settled for pot in self.pots):
                self.clock = until
                return
            step = min(STEP_HOURS, until - self.clock)
            for pot in self.pots:
                pot.wait(self.clock, step)
            self.clock += step
            self._spread()

    def _spread(self) -> None:
        for index, pot in enumerate(self.pots):
            for neighbour in self._beside(index):
                if pot.weeds >= SPREADS_AT and neighbour.soil:
                    neighbour.weeds_due = min(neighbour.weeds_due, self.clock)
                if pot.bugs >= SPREADS_AT and neighbour.crop is not None:
                    neighbour.bugs_due = min(neighbour.bugs_due, self.clock)

    def _beside(self, index: int) -> list[Pot]:
        return [self.pots[i] for i in (index - 1, index + 1) if 0 <= i < STATIONS]

    # ----- tending -----

    def why_not(self, act: Act) -> str | None:
        """Return why ``act`` can't be done now (``None`` if it can)."""
        if not 0 <= act.station < STATIONS:
            return "There's no stand there."
        pot = self.pots[act.station]
        refusals = {
            PLANT: self._why_not_plant(pot, act.crop),
            WATER: None if pot.crop is not None else "There's nothing planted there to water.",
            FEED: self._why_not_feed(pot, act.nutrient),
            WEED: None if pot.weeds > 0 else "There are no weeds there.",
            SPRAY: None if pot.crop is not None else "There's no plant there to spray.",
            HARVEST: None if pot.ripe else _not_ripe(pot),
            SOIL: None if pot.crop is None else "Harvest the plant before changing its soil.",
        }
        if act.action == WATER and pot.crop is not None and pot.water >= WET:
            return "It's already well watered."
        return refusals.get(act.action, "That can't be done in the shed.")

    def _why_not_plant(self, pot: Pot, crop: Crop | None) -> str | None:
        if crop is None:
            return "Pick a packet of seeds first."
        if pot.crop is not None:
            return "Something's already growing there."
        if self.seeds[crop] <= 0:
            return f"There are no {crop.label.lower()} seeds left."
        return None

    @staticmethod
    def _why_not_feed(pot: Pot, nutrient: Nutrient | None) -> str | None:
        if nutrient is None:
            return "Pick a feed first."
        if not pot.soil:
            return "There's no soil there to feed."
        if pot.nutrients[nutrient] >= WET:
            return f"Its soil has plenty of {nutrient.label}."
        return None

    def apply(self, act: Act, entry: Entry) -> None:
        """Do ``act`` (recorded by ``entry``), if it can be done; otherwise nothing."""
        if self.why_not(act) is not None:
            return
        pot = self.pots[act.station]
        now = self.clock
        if act.action == PLANT and act.crop is not None:
            if not pot.soil:
                pot.fill(now, _draw(entry, "weeds", WEEDS_AFTER))
            self.seeds[act.crop] -= 1
            pot.plant(act.crop, now, _draw(entry, "bugs", BUGS_AFTER))
        elif act.action == WATER:
            pot.give_water()
        elif act.action == FEED and act.nutrient is not None:
            pot.feed(act.nutrient)
        elif act.action == WEED:
            pot.pull_weeds(now, _draw(entry, "weeds", WEEDS_AFTER))
        elif act.action == SPRAY:
            pot.spray(now)
        elif act.action == HARVEST:
            crop = pot.harvest()
            if crop is not None:
                self.harvested[crop] += 1
                self.seeds[crop] += SEEDS_BACK
        elif act.action == SOIL:
            pot.fill(now, _draw(entry, "weeds", WEEDS_AFTER))


def _not_ripe(pot: Pot) -> str:
    if pot.crop is None:
        return "There's nothing there to harvest."
    return f"The {pot.crop.label.lower()} isn't ready yet ({pot.growth:.0%} grown)."


def build(entries: Iterable[Entry], until: datetime) -> Shed:
    """Return the shed at ``until``, from its ledger ``entries`` (in any order)."""
    shed = Shed()
    for entry in sorted(entries, key=lambda e: e.order):
        act = Act.of(entry)
        if act is None:
            continue
        shed.wait(hours(entry.at))
        shed.apply(act, entry)
    shed.wait(hours(until))
    return shed
