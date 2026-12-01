"""Domain: skills, rarities, categories, streaks, records and the plain data types."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import TypeVar


APP_NAME = "Number Go Up"
DATA_FOLDER_NAME = "NumberGoUp"
DATABASE_NAME = "numbergoup.db"
LEGACY_DATABASE_NAME = "daybook.db"
LEGACY_FOLDER_NAME = "Daybook"
LEGACY_JSON_NAME = "daybook.json"
BACKUPS_KEPT = 7

MAX_TITLE_LENGTH = 200
MAX_BULLET_LENGTH = 2000
MAX_NOTE_BULLETS = 500
MAX_LEGACY_IMPORT_BYTES = 20 * 1024 * 1024

T = TypeVar("T")


class UserError(Exception):
    """A problem the user can fix; its message is shown in the status bar."""


class Skill(str, Enum):
    """The six attributes that tasks train."""

    STRENGTH = "strength"
    DEXTERITY = "dexterity"
    CONSTITUTION = "constitution"
    INTELLIGENCE = "intelligence"
    WISDOM = "wisdom"
    CHARISMA = "charisma"

    @property
    def label(self) -> str:
        """Return the full name, such as ``Strength``."""
        return self.value.capitalize()

    @property
    def short(self) -> str:
        """Return the three-letter tag, such as ``STR``."""
        return self.value[:3].upper()

    @property
    def blurb(self) -> str:
        """Return what kind of task trains this skill."""
        return _SKILL_BLURBS[self]


_SKILL_BLURBS = {
    Skill.STRENGTH: "exercise and physical effort",
    Skill.DEXTERITY: "making, fixing, cooking and hands-on skills",
    Skill.CONSTITUTION: "health, rest and looking after yourself",
    Skill.INTELLIGENCE: "learning, coding and focused work",
    Skill.WISDOM: "planning, money, reflection and journaling",
    Skill.CHARISMA: "people, networking and socialising",
}

_SKILL_KEYWORDS = {
    Skill.STRENGTH: (
        "walk run jog gym dog park swim bike cycl ride lift workout exercise hike stretch "
        "yoga push squat steps train sport marathon"
    ),
    Skill.DEXTERITY: (
        "cook bake clean tidy fix repair build paint draw photo camera garden craft sew wash "
        "laundry dish guitar piano bird mow vacuum"
    ),
    Skill.CONSTITUTION: (
        "sleep water drink eat meal veg fruit doctor dentist medic vitamin rest bed health "
        "breakfast lunch dinner screen"
    ),
    Skill.INTELLIGENCE: (
        "code coding program python java learn study read book course research write project "
        "debug docs portfolio tutorial ship certif"
    ),
    Skill.WISDOM: (
        "plan budget invoice tax review journal reflect meditat organis organiz schedule admin "
        "financ bill goal declutter"
    ),
    Skill.CHARISMA: (
        "call friend family mum dad meet network client email messag social party chat visit "
        "linkedin apply interview pitch catch host"
    ),
}


def suggest_skills(title: str) -> tuple[Skill, ...]:
    """Guess which skills a task trains from the words in its title."""
    words = re.findall(r"[a-z]+", title.lower())
    return tuple(
        skill
        for skill, keys in _SKILL_KEYWORDS.items()
        if any(word.startswith(key) for word in words for key in keys.split())
    )


def skills_to_text(skills: Iterable[Skill]) -> str:
    """Return skills as stored in the database: ``strength,charisma``."""
    chosen = set(skills)
    return ",".join(skill.value for skill in Skill if skill in chosen)


def skills_from_text(text: str) -> tuple[Skill, ...]:
    """Read skills stored by :func:`skills_to_text`."""
    return tuple(Skill(part) for part in text.split(",") if part)


def ordered_skills(skills: Iterable[Skill]) -> tuple[Skill, ...]:
    """Return ``skills`` without repeats, in the standard order."""
    chosen = set(skills)
    return tuple(skill for skill in Skill if skill in chosen)


class Rarity(str, Enum):
    """How hard or uncommon a task is, which sets its XP."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return self.value.capitalize()

    @property
    def xp(self) -> int:
        """Return the XP each linked skill gets, before any streak bonus."""
        return _RARITY_XP[self]

    @property
    def hold_ms(self) -> int:
        """Return how long to hold a task to complete it; rarer is weightier."""
        return _RARITY_HOLD[self]

    @property
    def rank(self) -> int:
        """Return 0 for common up to 4 for legendary."""
        return list(Rarity).index(self)


_RARITY_XP = {
    Rarity.COMMON: 10,
    Rarity.UNCOMMON: 25,
    Rarity.RARE: 60,
    Rarity.EPIC: 150,
    Rarity.LEGENDARY: 400,
}
_RARITY_HOLD = {
    Rarity.COMMON: 200,
    Rarity.UNCOMMON: 280,
    Rarity.RARE: 350,
    Rarity.EPIC: 430,
    Rarity.LEGENDARY: 500,
}

STREAK_BONUS_STEP = 10
STREAK_BONUS_CAP = 5

JOURNAL_SKILLS = (Skill.WISDOM,)
_JOURNAL_TIERS = (
    (12, Rarity.LEGENDARY),
    (8, Rarity.EPIC),
    (5, Rarity.RARE),
    (3, Rarity.UNCOMMON),
    (1, Rarity.COMMON),
)


def journal_tier(bullets: int) -> Rarity | None:
    """Return the rarity a day's journal earns for ``bullets`` bullets."""
    return next((rarity for minimum, rarity in _JOURNAL_TIERS if bullets >= minimum), None)


def next_journal_tier(bullets: int) -> tuple[int, Rarity] | None:
    """Return how many bullets reach the next tier, and that tier."""
    for minimum, rarity in reversed(_JOURNAL_TIERS):
        if bullets < minimum:
            return minimum, rarity
    return None


def streak_bonus(earlier_days: int) -> int:
    """Return the XP bonus percentage for a streak of ``earlier_days`` before today."""
    return min(earlier_days, STREAK_BONUS_CAP) * STREAK_BONUS_STEP


def with_bonus(xp: int, bonus_percent: int) -> int:
    """Return ``xp`` raised by ``bonus_percent``."""
    return round(xp * (100 + bonus_percent) / 100)


def run_ending(days: set[date], last: date) -> int:
    """Return how many consecutive days in ``days`` end on ``last``."""
    count = 0
    while last - timedelta(days=count) in days:
        count += 1
    return count


def current_streak(days: set[date], today: date) -> int:
    """Return the live streak: it counts today, or ends yesterday if today isn't done yet."""
    return run_ending(days, today) or run_ending(days, today - timedelta(days=1))


def longest_streak(days: Iterable[date]) -> tuple[int, date | None]:
    """Return the longest run of consecutive days, and the day it ended."""
    best, best_end, run, previous = 0, None, 0, None
    for day in sorted(set(days)):
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        if run > best:
            best, best_end = run, day
        previous = day
    return best, best_end


class Category(str, Enum):
    """The area of life a task belongs to, used for browsing the catalogue."""

    SELF_CARE = "self_care"
    FITNESS = "fitness"
    HOUSEWORK = "housework"
    COOKING = "cooking"
    GARDEN = "garden"
    PETS = "pets"
    WORK = "work"
    BUSINESS = "business"
    LEARNING = "learning"
    CODING = "coding"
    CREATIVE = "creative"
    SOCIAL = "social"
    MONEY = "money"
    ADMIN = "admin"
    MINDFULNESS = "mindfulness"
    HOBBIES = "hobbies"
    COMMUNITY = "community"
    ADVENTURE = "adventure"
    MAINTENANCE = "maintenance"
    OTHER = "other"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return _CATEGORY_LABELS[self]

    @classmethod
    def parse(cls, value: str) -> Category:
        """Read a stored category, treating anything unknown as ``OTHER``."""
        try:
            return cls(value)
        except ValueError:
            return cls.OTHER


_CATEGORY_LABELS = {
    Category.SELF_CARE: "Self-care",
    Category.FITNESS: "Health & fitness",
    Category.HOUSEWORK: "Housework",
    Category.COOKING: "Cooking & food",
    Category.GARDEN: "Garden & outdoors",
    Category.PETS: "Pets",
    Category.WORK: "Work & career",
    Category.BUSINESS: "Freelance & business",
    Category.LEARNING: "Learning & study",
    Category.CODING: "Coding & tech",
    Category.CREATIVE: "Creative",
    Category.SOCIAL: "Social & family",
    Category.MONEY: "Money",
    Category.ADMIN: "Admin & errands",
    Category.MINDFULNESS: "Mindfulness",
    Category.HOBBIES: "Hobbies & play",
    Category.COMMUNITY: "Community & giving",
    Category.ADVENTURE: "Adventure & travel",
    Category.MAINTENANCE: "Maintenance & DIY",
    Category.OTHER: "Other",
}

_CATEGORY_KEYWORDS = {
    Category.SELF_CARE: "sleep bed shower bath skincare vitamin water haircut nap rest massage dentist",
    Category.FITNESS: "run jog gym workout exercise push squat yoga swim ride cycl steps stretch plank lift",
    Category.HOUSEWORK: "clean tidy dish laundry vacuum mop dust declutter wash sheets bins fridge",
    Category.COOKING: "cook bake meal recipe dinner lunch breakfast soup bread pasta kitchen",
    Category.GARDEN: "garden plant weed mow lawn compost seed prune mulch tree",
    Category.PETS: "dog dogs pet vet cat puppy walkies",
    Category.WORK: "work job career cv resume email meeting colleague interview deadline linkedin",
    Category.BUSINESS: "client invoice freelance gig proposal pitch business portfolio rate abn",
    Category.LEARNING: "learn study read course lesson language book exam tutorial",
    Category.CODING: "code coding program python java bug commit git deploy addon app api",
    Category.CREATIVE: "draw paint sketch write music song guitar design video art craft",
    Category.SOCIAL: "friend family call visit party date mum dad catch birthday",
    Category.MONEY: "budget save savings money spend bank debt invest super bill",
    Category.ADMIN: "admin errand form appointment renew post parcel paperwork passwords mail",
    Category.MINDFULNESS: "meditat breath gratitude mindful reflect journal calm",
    Category.HOBBIES: "bird birding game gaming puzzle lego hobby fishing photo",
    Category.COMMUNITY: "volunteer donate charity community neighbour fundraise",
    Category.ADVENTURE: "trip travel hike camp beach explore adventure museum surf",
    Category.MAINTENANCE: "fix repair car tyre tap paint drill shelf furniture build",
}


WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
EVERY_DAY = 0b1111111


def weekday_bit(day: date) -> int:
    """Return the schedule bit for ``day``'s weekday (Monday is bit 0)."""
    return 1 << day.weekday()


def describe_schedule(weekdays: int) -> str:
    """Describe a weekday mask, such as ``Every day``, ``Thu`` or ``Mon, Wed & Fri``."""
    if weekdays & EVERY_DAY == EVERY_DAY:
        return "Every day"
    names = [name for index, name in enumerate(WEEKDAY_NAMES) if weekdays & (1 << index)]
    if not names:
        return "Not scheduled"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " & " + names[-1]


class TaskKind(str, Enum):
    """Whether a task is ticked off by hand or tracked automatically."""

    NORMAL = "normal"
    JOURNAL = "journal"


@dataclass
class Task:
    """Something worth doing, which trains one or more skills when logged."""

    id: int
    title: str
    rarity: Rarity
    skills: tuple[Skill, ...]
    kind: TaskKind = TaskKind.NORMAL
    created: datetime = field(default_factory=datetime.now)
    category: Category = Category.OTHER
    starred: bool = False
    weekdays: int = 0

    @property
    def is_duty(self) -> bool:
        """Return whether the task is a weekly duty (scheduled on some days, not all)."""
        return 0 < self.weekdays < EVERY_DAY

    @property
    def is_every_day(self) -> bool:
        """Return whether the task is scheduled for every day."""
        return self.weekdays == EVERY_DAY


@dataclass(frozen=True)
class TaskState:
    """A task as it stands today."""

    task: Task
    done_today: bool
    streak: int
    best_streak: int
    times_logged: int
    bonus_percent: int
    last_logged: date | None = None
    recent_count: int = 0

    @property
    def reward(self) -> int:
        """Return the XP each skill gets for logging it today (or got, if done)."""
        return with_bonus(self.task.rarity.xp, self.bonus_percent)


@dataclass(frozen=True)
class DutyState:
    """One weekly duty on one day of the current week."""

    state: TaskState
    day: date
    done: bool

    @property
    def task(self) -> Task:
        """Return the duty's task."""
        return self.state.task


@dataclass(frozen=True)
class JournalState:
    """How a day's journal is doing as an automatic task."""

    day: date
    bullets: int
    tier: Rarity | None
    next_tier: tuple[int, Rarity] | None
    streak: int
    bonus_percent: int

    @property
    def reward(self) -> int:
        """Return the XP the day's journal is worth to each journal skill."""
        return 0 if self.tier is None else with_bonus(self.tier.xp, self.bonus_percent)


@dataclass(frozen=True)
class Progress:
    """A level, and how far through it."""

    level: int
    into: int
    needed: int
    total: int

    @property
    def fraction(self) -> float:
        """Return progress through the current level, 0 to 1."""
        return self.into / self.needed if self.needed else 0.0


def xp_for_next(level: int, scale: int = 1) -> int:
    """Return the XP needed to go from ``level`` to the next."""
    return round(60 * level**1.35) * scale


def progress_for(xp: int, scale: int = 1) -> Progress:
    """Work out the level reached with ``xp`` experience."""
    level, remaining = 1, xp
    while remaining >= xp_for_next(level, scale):
        remaining -= xp_for_next(level, scale)
        level += 1
    return Progress(level, remaining, xp_for_next(level, scale), xp)


CHARACTER_XP_SCALE = 4
_TITLES = (
    (25, "Legend"),
    (20, "Grandmaster"),
    (16, "Master"),
    (12, "Expert"),
    (8, "Adept"),
    (5, "Journeyman"),
    (3, "Apprentice"),
    (1, "Novice"),
)


def character_title(level: int) -> str:
    """Return the rank that goes with a character level."""
    return next(title for minimum, title in _TITLES if level >= minimum)


@dataclass(frozen=True)
class Records:
    """Personal bests and running totals."""

    current_streak: int
    longest_streak: int
    longest_streak_end: date | None
    best_day_xp: int
    best_day_xp_date: date | None
    best_day_tasks: int
    best_day_tasks_date: date | None
    best_journal: int
    best_journal_date: date | None
    total_logged: int
    by_rarity: dict[Rarity, int]
    top_streaks: list[tuple[Task, int, int]]
    by_category: dict[Category, int] = field(default_factory=dict)
    today_xp: int = 0
    today_tasks: int = 0
    prior_best_xp: int = 0
    prior_best_tasks: int = 0

    def beaten_by(self, after: Records) -> list[str]:
        """Return the records ``after`` breaks that this snapshot hadn't yet.

        Each fires once: at the moment today first passes the best of earlier days.
        """
        beaten = []
        if self.longest_streak and after.longest_streak > self.longest_streak:
            beaten.append(f"Longest streak: {after.longest_streak} days")
        if after.prior_best_xp and self.today_xp <= after.prior_best_xp < after.today_xp:
            beaten.append(f"Most XP in a day: {after.today_xp:,}")
        if (
            after.prior_best_tasks
            and self.today_tasks <= after.prior_best_tasks < after.today_tasks
        ):
            beaten.append(f"Most tasks in a day: {after.today_tasks}")
        return beaten


@dataclass(frozen=True)
class Outcome:
    """What a change to XP earned: awards, level-ups and records."""

    awards: dict[Skill, int]
    bonus_percent: int
    skill_level_ups: list[tuple[Skill, int]]
    character_level_up: int | None
    new_records: list[str]
    rarity: Rarity | None = None
    task: Task | None = None

    @property
    def celebrated(self) -> bool:
        """Return whether this deserves the big fanfare."""
        return bool(
            self.skill_level_ups
            or self.character_level_up
            or self.new_records
            or self.rarity in (Rarity.EPIC, Rarity.LEGENDARY)
        )


@dataclass(frozen=True)
class JournalEntry:
    """One bullet in the journal, filed under the date it was written for."""

    id: int
    day: date
    text: str
    position: float
    created: datetime
    updated: datetime


class NoteColour(str, Enum):
    """The border colours a note can have."""

    BLUE = "blue"
    GREEN = "green"
    PINK = "pink"
    PURPLE = "purple"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return self.value.capitalize()

    def next(self) -> NoteColour:
        """Return the colour after this one, wrapping around."""
        members = list(NoteColour)
        return members[(members.index(self) + 1) % len(members)]


@dataclass(frozen=True)
class Note:
    """A post-it style note: an optional title and a list of bullets."""

    id: int
    title: str
    bullets: tuple[str, ...]
    colour: NoteColour
    created: datetime
    updated: datetime

    @property
    def heading(self) -> str:
        """Return the title, or the first bullet if there is no title."""
        return self.title or (self.bullets[0] if self.bullets else "Untitled note")


def clean_note(title: str, bullets: Iterable[str]) -> tuple[str, tuple[str, ...]]:
    """Tidy a note's title and bullets, dropping empty bullets.

    Raises:
        UserError: If the note is empty or too large.
    """
    clean_title = " ".join(title.split())
    if len(clean_title) > MAX_TITLE_LENGTH:
        raise UserError(f"A note title is limited to {MAX_TITLE_LENGTH} characters.")
    kept = tuple(" ".join(bullet.split()) for bullet in bullets if bullet.strip())
    if not clean_title and not kept:
        raise UserError("Write something in the note before saving it.")
    if len(kept) > MAX_NOTE_BULLETS:
        raise UserError(f"A note is limited to {MAX_NOTE_BULLETS} bullets.")
    if any(len(bullet) > MAX_BULLET_LENGTH for bullet in kept):
        raise UserError(f"A bullet is limited to {MAX_BULLET_LENGTH:,} characters.")
    return clean_title, kept


class Corner(str, Enum):
    """Where the mini window sits on screen."""

    FREE = "free"
    TOP_RIGHT = "top_right"
    BOTTOM_RIGHT = "bottom_right"
    BOTTOM_LEFT = "bottom_left"
    TOP_LEFT = "top_left"

    @property
    def label(self) -> str:
        """Return the name shown to the user."""
        return "Anywhere" if self is Corner.FREE else self.value.replace("_", " ").capitalize()

    def next(self) -> Corner:
        """Return the corner after this one, wrapping around."""
        members = list(Corner)
        return members[(members.index(self) + 1) % len(members)]


def clean_text(text: str, what: str = "Text", limit: int = MAX_TITLE_LENGTH) -> str:
    """Return ``text`` on one line, with surrounding and repeated whitespace removed.

    Raises:
        UserError: If nothing is left, or it is longer than ``limit`` characters.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        raise UserError(f"{what} can't be empty.")
    if len(cleaned) > limit:
        raise UserError(f"{what} is too long (the limit is {limit:,} characters).")
    return cleaned


def short_date(value: date) -> str:
    """Return a compact date such as ``Thu 26 Nov``."""
    return f"{value:%a} {value.day} {value:%b}"


def long_date(value: date) -> str:
    """Return a full date such as ``Thursday 26 November 2026``."""
    return f"{value:%A} {value.day} {value:%B %Y}"


def now_text() -> str:
    """Return the current local time as stored in the database."""
    return datetime.now().isoformat(timespec="seconds")
