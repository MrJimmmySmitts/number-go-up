"""The Adventurers' board: Kinship's game, short choose-a-path trips (no toolkit).

A party of patrons sets out for a :class:`Destination`. At each stop on the way
there's a :class:`Scene` with two ways forward: a sure one, worth one trophy,
or a bold one, worth two if it comes off and none if it doesn't. A trip ends
with a bonus for the destination and a short story for the Tavern's chronicle.
Nothing is ever lost: a bold choice that misses only makes a better story.

**Kinship level** opens further destinations, makes bold choices come off more
often, and keeps more trips a day. Like the Forge's pieces, trips are free and
unlimited, but only a few a day are kept (:func:`daily_trips`); after that
they're practice.

Trophies pay for the Taproom's later upgrades (:mod:`numbergoup.games.upgrades`).
Its state is worked out from ledger entries (:mod:`numbergoup.games.ledger`):

* ``trip`` - ``destination`` (its key), ``trophies`` and ``story`` (a list of
  lines): a trip kept. Trophies are capped at the most the destination can give.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from numbergoup.games.ledger import Entry

GAME = "adventurers"
TRIP = "trip"

SURE_TROPHIES = 1
BOLD_TROPHIES = 2
FIRST_LUCK = 0.5  # how often a bold choice comes off at Kinship level 0
LUCK_PER_LEVEL = 0.03
MOST_LUCK = 0.8
FIRST_TRIPS = 2  # trips kept a day at Kinship level 0
KINSHIP_LEVELS_PER_TRIP = 4  # one more a day every this many Kinship levels
MOST_TRIPS = 6
CHRONICLE_LENGTH = 5  # the latest stories the board shows


class Destination(Enum):
    """Where a party can go: (key, name, Kinship level, stops, trophies for getting there)."""

    MILL = ("mill", "The old mill", 1, 2, 0)
    WOOD = ("wood", "Whispering wood", 4, 3, 1)
    CRYPT = ("crypt", "Sunken crypt", 8, 3, 2)
    PEAK = ("peak", "Dragon's peak", 12, 4, 4)

    def __init__(self, key: str, label: str, kinship: int, stops: int, bonus: int) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.kinship = kinship
        self.stops = stops
        self.bonus = bonus

    @classmethod
    def from_key(cls, key: object) -> Destination | None:
        """Return the destination stored as ``key``, or ``None``."""
        return next((d for d in cls if d.key == key), None)

    @property
    def most(self) -> int:
        """Return the most trophies a trip here can bring back (every bold choice paying)."""
        return self.stops * BOLD_TROPHIES + self.bonus


@dataclass(frozen=True)
class Scene:
    """A stop on the way: what the party finds, its two ways forward, and how each goes."""

    prompt: str
    sure: str  # the sure way forward
    bold: str  # the bold one
    sure_text: str  # what happened (each "The party ...")
    bold_text: str  # ... when the bold way comes off
    miss_text: str  # ... when it doesn't


SCENES = (
    Scene(
        "The road forks at a mossy signpost.",
        "Take the worn path",
        "Follow the fox tracks",
        "The party took the worn path and found a dropped purse.",
        "The party followed a fox to a hidden cache.",
        "The party followed a fox in circles and came back empty-handed.",
    ),
    Scene(
        "A locked chest sits in the ferns.",
        "Search the old camp",
        "Pick the lock",
        "The party searched an old camp and found a brass buckle.",
        "The party picked the lock: a silver goblet inside!",
        "The party snapped their pick, and the chest stayed shut.",
    ),
    Scene(
        "A rope bridge sways over a gorge.",
        "Walk the long way round",
        "Cross the bridge",
        "The party walked the long way and spotted a carved token.",
        "The party crossed the bridge and met a hermit with a gift.",
        "The party turned back halfway across, knees shaking.",
    ),
    Scene(
        "A cloaked stranger asks to share the fire.",
        "Share the fire",
        "Ask for their secret",
        "The party shared the fire and traded stories for a charm.",
        "The party learned of a buried relic and dug it up.",
        "The party asked too much; the stranger was gone by morning.",
    ),
    Scene(
        "A cave breathes cold air.",
        "Camp at the mouth",
        "Go deep inside",
        "The party camped at the cave's mouth and found an old lantern.",
        "The party went deep and came out with a glittering geode.",
        "The party went deep, got lost, and found only bats.",
    ),
    Scene(
        "A river runs fast and clear.",
        "Fish from the bank",
        "Dive for the glint",
        "The party fished from the bank and hooked a lost ring.",
        "The party dived and surfaced with a gold coin.",
        "The party dived for a glint that was only a pebble.",
    ),
    Scene(
        "A ruined tower leans over the trail.",
        "Search the rubble",
        "Climb to the top",
        "The party searched the rubble and found a cracked shield.",
        "The party climbed the tower and took the banner from its top.",
        "The party climbed halfway before the stairs gave out.",
    ),
    Scene(
        "Something large snuffles in the dark.",
        "Wait quietly",
        "Track it",
        "The party waited quietly; it left a shed scale behind.",
        "The party tracked it to its nest and borrowed a shiny thing.",
        "The party tracked it and was chased all the way back.",
    ),
)


def luck(kinship_level: int) -> float:
    """Return how often a bold choice comes off at ``kinship_level`` (0 to 1)."""
    return min(MOST_LUCK, FIRST_LUCK + LUCK_PER_LEVEL * kinship_level)


def daily_trips(kinship_level: int) -> int:
    """Return how many trips a day are kept at ``kinship_level``."""
    return min(MOST_TRIPS, FIRST_TRIPS + kinship_level // KINSHIP_LEVELS_PER_TRIP)


@dataclass(frozen=True)
class Outcome:
    """How one stop went: the way chosen, whether it came off, and what it brought."""

    scene: Scene
    bold: bool
    trophies: int
    text: str


@dataclass
class Trip:
    """A trip under way: its stops, the luck of each, and how the stops so far went."""

    destination: Destination
    scenes: tuple[Scene, ...]
    rolls: tuple[float, ...]  # one a stop: a bold choice comes off if its roll is under luck
    luck: float
    outcomes: list[Outcome] = field(default_factory=list)

    @classmethod
    def start(
        cls, destination: Destination, kinship_level: int, rng: random.Random | None = None
    ) -> Trip:
        """Set out for ``destination``: its stops are drawn from :data:`SCENES`."""
        rng = rng or random.Random()  # noqa: S311 - which scenes come up, not a secret
        scenes = tuple(rng.sample(SCENES, destination.stops))
        rolls = tuple(rng.random() for _ in scenes)
        return cls(destination, scenes, rolls, luck(kinship_level))

    @property
    def done(self) -> bool:
        """Return whether every stop has been passed."""
        return len(self.outcomes) >= len(self.scenes)

    @property
    def scene(self) -> Scene | None:
        """Return the stop the party is at now (``None`` once the trip is over)."""
        return None if self.done else self.scenes[len(self.outcomes)]

    def choose(self, *, bold: bool) -> Outcome | None:
        """Take the sure or the bold way at this stop; ``None`` if the trip is over."""
        scene = self.scene
        if scene is None:
            return None
        if not bold:
            outcome = Outcome(scene, bold=False, trophies=SURE_TROPHIES, text=scene.sure_text)
        elif self.rolls[len(self.outcomes)] < self.luck:
            outcome = Outcome(scene, bold=True, trophies=BOLD_TROPHIES, text=scene.bold_text)
        else:
            outcome = Outcome(scene, bold=True, trophies=0, text=scene.miss_text)
        self.outcomes.append(outcome)
        return outcome

    @property
    def trophies(self) -> int:
        """Return the trophies so far (with the destination's bonus once the trip is over)."""
        found = sum(outcome.trophies for outcome in self.outcomes)
        return found + (self.destination.bonus if self.done else 0)

    @property
    def story(self) -> tuple[str, ...]:
        """Return the trip's story so far, a line a stop."""
        return tuple(outcome.text for outcome in self.outcomes)


@dataclass(frozen=True)
class Journey:
    """A trip kept: where it went, what it brought back, its story and when."""

    destination: Destination
    trophies: int
    story: tuple[str, ...]
    at: datetime


@dataclass(frozen=True)
class Board:
    """The Adventurers' board as its ledger entries make it."""

    journeys: tuple[Journey, ...] = ()

    @property
    def trophies_made(self) -> int:
        """Return every trophy ever brought back."""
        return sum(journey.trophies for journey in self.journeys)

    def kept_on(self, day: date) -> int:
        """Return how many trips were kept on ``day`` (in local time)."""
        return sum(1 for journey in self.journeys if journey.at.astimezone().date() == day)

    def chronicle(self, length: int = CHRONICLE_LENGTH) -> tuple[Journey, ...]:
        """Return the latest ``length`` trips kept, newest first."""
        return tuple(reversed(self.journeys[-length:])) if length > 0 else ()


def build(entries: list[Entry]) -> Board:
    """Work out the board from its ledger ``entries`` (any order, any device)."""
    journeys = []
    for entry in sorted((e for e in entries if e.game == GAME), key=lambda e: e.order):
        destination = Destination.from_key(entry.data.get("destination"))
        if entry.action != TRIP or destination is None:
            continue
        trophies = entry.data.get("trophies", 0)
        trophies = trophies if isinstance(trophies, int) and trophies > 0 else 0
        story = entry.data.get("story", [])
        lines = (
            tuple(line for line in story if isinstance(line, str))
            if isinstance(story, list)
            else ()
        )
        journeys.append(Journey(destination, min(trophies, destination.most), lines, entry.at))
    return Board(tuple(journeys))


def why_not_keep(
    board: Board, destination: Destination, kinship_level: int, day: date
) -> str | None:
    """Return why a trip to ``destination`` can't be kept on ``day``, or ``None`` if it can."""
    if kinship_level < destination.kinship:
        return f"{destination.label} needs Kinship level {destination.kinship}."
    if board.kept_on(day) >= daily_trips(kinship_level):
        return "Today's trips are done: more are practice until tomorrow."
    return None
