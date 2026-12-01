"""Daybook: a loot table of life tasks that levels you up, beside a dated bullet journal.

Run it by double-clicking this file. On Windows, ``.pyw`` files open with
``pythonw`` so no console window appears. Needs Python 3.10 or newer and uses
only the standard library.

Everything is saved as you go, to an SQLite database:

* Windows: ``%APPDATA%\\Daybook\\daybook.db``
* macOS:   ``~/Library/Application Support/Daybook/daybook.db``
* Linux:   ``~/.local/share/daybook/daybook.db``

Set the ``DAYBOOK_DATA_DIR`` environment variable to keep it somewhere else.
Sound effects are generated on first run into a ``sounds`` folder beside it.

The file is laid out in five layers, each depending only on the ones above it:
domain (records and rules), storage (the database), service (the operations
the UI calls), sound, and UI (Tkinter).
"""

from __future__ import annotations

import contextlib
import ctypes
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import tkinter as tk
import wave
from array import array
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, simpledialog
from typing import Any, TypeVar

APP_NAME = "Daybook"
DATABASE_NAME = "daybook.db"
LEGACY_JSON_NAME = "daybook.json"

T = TypeVar("T")


# =============================================================================
# Domain
# =============================================================================


class DaybookError(Exception):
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
    def delay_ms(self) -> int:
        """Return how long the completion ring takes to fill; rarer is weightier."""
        return _RARITY_DELAY[self]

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
_RARITY_DELAY = {
    Rarity.COMMON: 350,
    Rarity.UNCOMMON: 450,
    Rarity.RARE: 600,
    Rarity.EPIC: 800,
    Rarity.LEGENDARY: 1100,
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

    @property
    def reward(self) -> int:
        """Return the XP each skill gets for logging it today (or got, if done)."""
        return with_bonus(self.task.rarity.xp, self.bonus_percent)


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
    return int(round(60 * level**1.35)) * scale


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
        if after.prior_best_tasks and self.today_tasks <= after.prior_best_tasks < after.today_tasks:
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


def clean_text(text: str, what: str = "Text") -> str:
    """Return ``text`` on one line, with surrounding and repeated whitespace removed.

    Raises:
        DaybookError: If nothing is left.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        raise DaybookError(f"{what} can't be empty.")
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


@dataclass(frozen=True)
class CatalogueItem:
    """One built-in task."""

    title: str
    category: Category
    rarity: Rarity
    skills: tuple[Skill, ...]
    starter: bool


_RARITY_CODES = {
    "c": Rarity.COMMON,
    "u": Rarity.UNCOMMON,
    "r": Rarity.RARE,
    "e": Rarity.EPIC,
    "l": Rarity.LEGENDARY,
}
_SKILL_CODES = {skill.short: skill for skill in Skill}


def parse_catalogue(text: str) -> tuple[CatalogueItem, ...]:
    """Read the built-in catalogue.

    The format is a ``[category]`` heading followed by one task per line:
    a rarity letter (c, u, r, e, l), the skill tags, then the title. A leading
    ``*`` marks a task that starts in My tasks on a brand-new database.
    """
    items: list[CatalogueItem] = []
    category = Category.OTHER
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("["):
            category = Category(line.strip("[]"))
            continue
        starter = line.startswith("*")
        code, *rest = line.lstrip("*").split(" ")
        skills: list[Skill] = []
        while rest and rest[0] in _SKILL_CODES:
            skills.append(_SKILL_CODES[rest.pop(0)])
        items.append(
            CatalogueItem(" ".join(rest), category, _RARITY_CODES[code], tuple(skills), starter)
        )
    return tuple(items)


_CATALOGUE_TEXT = """
[self_care]
*c CON Drink two litres of water
c CON Take your vitamins
c CON WIS Take a long shower or bath
c CON Brush and floss before bed
c CON Moisturise and wear sunscreen
*c CON In bed before midnight
c CON Wake up at your planned time
c CON WIS No screens for the last hour before bed
c CON Eat a proper breakfast
*c CON Eat fruit and veg with every meal
c CON Skip the sugary drinks today
c CON Caffeine-free afternoon
c CON WIS Take a 20-minute power nap
c WIS CON Sit in the sun for 15 minutes
*c DEX Make the bed
c CON WIS Get dressed properly, even working from home
c CON Drink a glass of water first thing
c CON Eat dinner at the table, not the couch
c CON Take your medication on time
c CON WIS Open the windows and let fresh air in
c CON Have a healthy snack instead of junk
c CON WIS Listen to calming music to wind down
c CON Do a skincare routine
c CON Put the phone in another room overnight
u CON Get a haircut
u CON DEX Full grooming session
u WIS CON Take a proper lunch break away from the desk
u WIS Say no to something that would overload you
u CON Alcohol-free day
u CON CHA Get a massage
u CON WIS Have a lazy morning with no alarm
u CON Eat three vegetables you rarely eat
u CON Drink no coffee today
u CON WIS Take a full day off without work
u CON Get eight hours of sleep
u CON WIS Do something purely for fun
u CON Cook a nourishing meal for yourself
u CON WIS Have a long bath with a book
r CON Go to the dentist
r CON Full health check-up with your GP
r CON WIS Complete screen-free evening
r CON Replace worn-out shoes or pillows
r WIS CON Take a mental health day and actually rest
r CON STR Sauna or hot springs session
r CON Get your eyes tested
r CON WIS Sort out a health issue you've been putting off
r CON Skin check
e CON WIS Eight-hour sleeps every night for a week
e CON Alcohol-free month
e CON WIS Spa or wellness day out
e CON WIS Keep a sleep routine for a fortnight
e CON Cut sugar for a month
l CON WIS Keep the sleep routine for a whole month
l CON Break a bad habit for good (90 days clean)
l CON WIS Book and take a proper week-long holiday

[fitness]
*c STR 10-minute walk
c STR 20 push-ups
c STR 50 squats
c STR CON Plank for two minutes total
c STR Take the stairs instead of the lift
c STR CON 10,000 steps
c STR CON Morning mobility routine
c STR Stand up and move every hour
c STR CON 15 minutes of yoga
*c STR CON Stretch for 10 minutes
c STR 30 sit-ups or crunches
c STR CON Walk to the shops instead of driving
c STR Dance around the house for a song or three
c STR CON 5-minute cold shower finish
c STR 100 skips with a rope
*u STR 30 minutes of exercise
u STR CON Go for a jog
u STR Bodyweight circuit workout
u STR Gym session
u STR CON Bike ride
u STR CON Swim laps
u STR CON Hill or stair repeats
u STR DEX Play a sport for an hour
u STR CON Hour-long walk
u STR CON Foam roll and stretch after a workout
u STR CHA Group fitness class
u STR DEX Kick a ball or shoot hoops for half an hour
u STR CON Pilates session
u STR Kettlebell workout
u STR CON 15,000 steps
u STR DEX Martial arts or boxing session
r STR CON Run 5 km or an hour-long workout
r STR New personal best on a lift
r STR CON Ride 30 km
r STR DEX Climbing or bouldering session
r STR CON Swim a kilometre
r STR CON Ten-kilometre walk
r STR WIS Work out every day this week
r STR CON Run 5 km without stopping
r STR 20,000 steps in a day
r STR DEX Try a new sport
e STR CON Run 10 km
e STR CON Ride 100 km
e STR 100 push-ups in one session
e STR Your first unassisted pull-up
e STR CHA Enter a fun run or community race
e STR CON Swim 3 km
e STR WIS Train consistently for a month
l STR CON Run a half marathon
l STR CON Run a marathon
l STR CON Finish a triathlon
l STR WIS Complete a 12-week training program
l STR CON Hit your goal weight or fitness test

[housework]
*c DEX Do the dishes
c DEX Wipe down the kitchen benches
c DEX Take out the bins
*c DEX Tidy the desk
c DEX Put away clean laundry
c DEX Quick 10-minute tidy
c DEX Empty the dishwasher
c DEX Sweep the floor
c DEX Clean the bathroom sink and mirror
c DEX Water the indoor plants
c DEX Hang out a load of washing
c DEX WIS Clear the kitchen table
c DEX Wipe the stovetop
c DEX Make the house smell nice (open up, candles, flowers)
c DEX Clear the couch and coffee table
c DEX Wipe down light switches and door handles
c DEX Sort the recycling
c DEX Put shoes and coats away
u DEX Laundry, washed to folded
u DEX STR Vacuum the house
u DEX STR Mop the floors
u DEX Clean the bathroom
u DEX Clean the toilet
u DEX Change the bed sheets
u DEX Clean out the fridge
u DEX Clean the microwave and oven door
u DEX WIS Declutter one drawer
u DEX Dust the shelves and surfaces
u DEX Iron a week of shirts
u DEX STR Wash the windows
u DEX Clean the shower screen
u DEX Wash the bath mats and towels
u DEX Clean the kitchen sink and drain
u DEX WIS Tidy the linen cupboard
u DEX Clean the skirting boards
u DEX STR Shake out the rugs
r DEX STR Clean a whole room properly
r DEX Clean the oven
r DEX WIS Declutter a whole wardrobe
r DEX STR Clean behind and under the furniture
r DEX WIS Sort and donate a box of stuff
r DEX Defrost and clean the freezer
r DEX STR Wash the curtains or blinds
r DEX WIS Organise the pantry
r DEX Clean the range hood and filters
r DEX STR Flip and vacuum the mattress
r DEX WIS Sort the paperwork drawer
e STR DEX Deep-clean the house
e DEX WIS Declutter the garage or shed
e DEX STR Steam-clean the carpets
e DEX WIS Declutter a whole category: clothes, books or papers
e DEX STR Spring-clean every room in one weekend
l DEX WIS Declutter the entire house
l STR DEX Move house
l DEX WIS Keep the house tidy every day for a month

[cooking]
c DEX CON Pack a healthy lunch
c DEX CON Make a healthy breakfast
c CON Eat a home-cooked meal
c DEX Plan tonight's dinner
c DEX Make a smoothie
c DEX CON Make a salad
c DEX WIS Write the shopping list
c DEX Use up leftovers
c DEX Make a proper pot of coffee or tea
c DEX CON Cut up fruit and veg for snacks
c DEX Make a sandwich worth bragging about
c DEX CON Cook eggs three different ways
c DEX Toast and grind your own spices
u DEX CON Cook a proper meal
u DEX Bake bread
u DEX Bake a cake or biscuits
u DEX CON Make soup from scratch
u DEX WIS Plan the week's meals
u DEX Make pasta sauce from scratch
u DEX CON Cook a vegetarian dinner
u DEX CHA Cook dinner for someone
u DEX Cook with an ingredient you've never used
u DEX Make homemade pizza
u DEX CON Make a big batch to freeze
u DEX Make a stir-fry with whatever's in the fridge
u DEX Make your own salad dressing
u DEX CON Make a slow-cooker meal
u DEX Make pancakes or waffles from scratch
u DEX Grill or barbecue a meal
r DEX CON Cook something new
r DEX CON Meal prep lunches for the week
r DEX Make fresh pasta by hand
r DEX Bake sourdough
r DEX INT Learn a new cooking technique
r DEX CHA Cook a three-course dinner
r DEX Make stock or curry paste from scratch
r DEX WIS Cook every dinner at home this week
r DEX Make dumplings from scratch
r DEX Bake a pie or tart from scratch
r DEX INT Cook a dish from a cuisine you've never tried
r DEX Make jam, pickles or preserves
e DEX CHA Host friends for dinner
e DEX INT Master a signature dish
e DEX Cook a full roast with all the trimmings
e DEX CHA Cater a party or big family meal
e DEX INT Raise your own sourdough starter
e DEX Make a layered celebration cake
e DEX WIS Cook a new recipe every week for a month
l DEX CHA Cook a holiday feast for the family
l DEX INT Complete a cooking course
l DEX INT Write your own recipe book

[garden]
c DEX Water the garden
c DEX Pull weeds for 10 minutes
c DEX Check the veggie patch
c DEX STR Sweep the paths and deck
c WIS Spend 15 minutes outdoors
c DEX Fill the bird bath
c DEX Pick herbs from the garden
c DEX STR Rake leaves
c DEX Deadhead the flowers
c DEX Empty the kitchen scraps into the compost
c DEX Check plants for pests
c DEX Move pot plants into better light
u DEX STR Mow the lawn
u DEX Plant something new
u DEX STR Weed a whole garden bed
u DEX Prune the shrubs
u DEX Repot a plant
u DEX STR Turn the compost
u DEX Sow seeds
u DEX Fertilise the garden
u DEX STR Edge and trim the lawn
u DEX Harvest from the veggie patch
u DEX Take cuttings to propagate
u DEX Clean and oil the garden tools
u DEX STR Clear out a weedy corner
u DEX WIS Start a seed tray indoors
r DEX STR Build a raised garden bed
r DEX STR Clean the gutters
r DEX STR Pressure-wash the driveway or deck
r DEX Plant a fruit tree
r DEX WIS Plan the next planting season
r DEX STR Mulch the whole garden
r DEX Set up drip irrigation
r DEX WIS Set up a worm farm or compost bay
r DEX Build a trellis for climbers
r DEX STR Re-turf a bare patch of lawn
e DEX WIS Grow something from seed to harvest
e DEX STR Landscape a section of the garden
e DEX STR Build a garden shed or pergola
e DEX WIS Plant a native garden for birds and bees
e DEX STR Put in a new garden path
l DEX WIS Grow enough veg to skip buying it for a month
l DEX STR Transform the whole backyard

[pets]
c CHA CON Feed the dogs
c STR CHA Play fetch with the dogs
c DEX Refill the water bowls
c DEX Pick up after the dogs in the yard
c CHA Practise a trick with the dogs
c DEX Brush the dogs
c CHA Cuddle time with the pets
c CHA WIS Five minutes of recall practice
c DEX Check the dogs for ticks and burrs
c CHA Give the dogs a puzzle toy or snuffle mat
*u STR CHA Take the dogs to the park
u STR Long walk with the dogs
u DEX Bath the dogs
u DEX Wash the pet bedding
u DEX WIS Trim the dogs' nails
u CHA WIS Training session with the dogs
u DEX Clean the dog bowls and feeding area
u STR CHA Take the dogs to the beach
u DEX WIS Restock pet food and supplies
u CHA Play date with other dogs
u DEX Make homemade dog treats
u STR CHA Run or ride with the dogs
u DEX Clean the dogs' teeth
r CON WIS Vet check-up for the pets
r STR CHA Dog hike on a new trail
r CHA WIS Teach the dogs a new trick
r DEX Flea, tick and worming treatment
r DEX Full groom for the dogs
r CHA DEX Take great photos of the pets
r CHA Dog-friendly day out
r DEX WIS Pet-proof a room or the yard
r CHA STR Try a dog sport (agility, scent work)
e CHA WIS Finish an obedience course
e STR CHA Weekend away with the dogs
e DEX STR Build a kennel or dog run
e CHA WIS Fix a problem behaviour for good
l CHA WIS Train the dogs to reliable off-lead recall
l CHA Foster or adopt a rescue animal

c DEX Rotate the dogs' toys
u CHA DEX Take the dogs somewhere they've never been

[work]
*c CHA Reply to messages and emails
c WIS Write today's top three priorities
c INT 25-minute focus session
c WIS Tidy the computer desktop and downloads
c CHA WIS Send a status update to a client or team
c WIS Close all the tabs you don't need
c INT WIS Set a timer and work without distractions
c WIS Review yesterday's notes
c CHA Answer one email you've been avoiding
c INT Learn a new keyboard shortcut
*u WIS Plan tomorrow
u INT Two focus sessions back to back
u INT WIS Inbox zero
*u CHA INT Apply for a freelance gig
u CHA Follow up on a lead
u WIS Review the week's calendar
u INT CHA Update your LinkedIn profile
u INT Polish your CV
u CHA Reach out to an old colleague
u INT Write a cover letter
u WIS INT Write up meeting notes and actions
u CHA WIS Ask for feedback on your work
u INT Finish a task you've been putting off
u WIS Organise your project folders
u CHA Thank someone for their help at work
*r INT Two hours of deep work on a project
r CHA INT Send a proposal or pitch
r CHA Attend a networking event or meetup
r INT CHA Do a job or client interview
*r WIS Weekly review and plan
r INT Finish a work project milestone
r CHA WIS Negotiate a rate or salary
r INT WIS Set quarterly career goals
r CHA Coffee chat with someone in your field
r INT Four hours of deep work in a day
r CHA INT Apply for three jobs or gigs
e CHA WIS Land a new client
e INT CHA Get a job offer
e INT Finish a major project
e CHA INT Give a talk or presentation
e INT CHA Publish a portfolio piece or blog post
e INT WIS Learn a skill that gets you paid more
l INT CHA WIS Deliver a paid freelance project end to end
l CHA WIS Land a long-term contract
l INT WIS Hit a full year of income goals

[business]
c WIS Log your hours
c WIS Check for unpaid invoices
c INT CHA Check the freelance job boards
c CHA Reply to a client within the hour
c WIS Log business expenses
c CHA Comment on a contact's post
c WIS Update your project tracker
c CHA Save a promising lead for later
c INT Bookmark a site you'd love to build for
u WIS Send an invoice
u CHA Pitch one potential client
u WIS Back up work files
u INT Update your portfolio page
u CHA Ask a happy client for a testimonial
u WIS Review your rates
u CHA INT Write a LinkedIn post
u WIS Organise receipts for tax
u INT WIS Write a proposal template
u CHA Join a freelancer community or forum
u CHA Chase an overdue invoice politely
u INT Research a niche you could serve
u CHA Send a project wrap-up email
r INT CHA Write a portfolio case study
r WIS Quarterly tax prep
r INT DEX Redesign your portfolio site
r CHA Get a referral from a past client
r WIS Set up a business bank account
r INT WIS Write a services and pricing page
r CHA INT Cold-email ten prospects
r WIS Create a contract template
r INT Automate a repetitive business task
r CHA Finish a client project ahead of schedule
e CHA WIS Sign a retainer client
e INT CHA Launch your freelance website
e WIS Register a business name and ABN
e CHA INT Get a five-star review
e INT DEX Build a template, course or plugin to sell
e CHA WIS Double your rate with a new client
l INT CHA DEX Launch a product that makes its first sale
l WIS CHA Earn a full month's income from freelancing
l CHA WIS Book out a whole month in advance

[learning]
*c INT Read for 15 minutes
c INT Watch an educational video
c INT Learn five new words in another language
c INT Listen to an educational podcast
c INT WIS Review your notes
c INT One lesson on a learning app
c INT Look up something you've wondered about
c INT Flashcard review session
c INT Learn one new fact and tell someone
c INT Read a Wikipedia article end to end
c INT WIS Write down one thing you learned today
*u INT Read a chapter of a technical book
u INT 30 minutes of language practice
u INT Take notes on an article
u INT Watch a lecture or talk
u INT WIS Summarise what you learned today
u INT Study for an hour
u INT CHA Explain something you learned to someone
u INT Crossword or logic puzzle
u INT Read a long-form article
u INT DEX Follow a hands-on tutorial
u INT Practise touch typing for 15 minutes
u INT WIS Make a mind map of a topic
*r INT Finish a course module or tutorial
r INT WIS Write a one-page summary of a book
r INT Study for three hours
r INT CHA Hold a conversation in another language
r INT Pass a quiz or practice exam
r INT CHA Attend a workshop or class
r INT Learn the basics of a new subject
r INT WIS Read a classic you've always meant to
r INT Memorise something worth knowing by heart
*e INT WIS Finish a book
e INT Complete an online course
e INT Pass an exam
e INT CHA Teach a class or workshop
e INT WIS Read five books in a month
e INT Study every day for a month
*l INT WIS Earn a certification
l INT Become conversational in a new language
l INT WIS Read 24 books in a year
l INT Finish a degree or diploma

[coding]
c INT Commit code today
c INT Fix a small bug
c INT Solve a coding kata
c INT Read some documentation properly
c INT WIS Write tests for one function
c INT Tidy up a messy function
c INT Review a pull request
c INT Update a project's dependencies
c INT WIS Write a clear commit history today
c INT Delete dead code
c INT Close an old GitHub issue
*u INT 30 minutes of coding practice
u INT Solve a medium LeetCode problem
u INT Learn a new library or API
u INT WIS Refactor a module
u INT Write documentation for a project
u INT CHA Answer a question on a forum or Discord
u INT Work through a tutorial chapter
u INT Write a script to automate something
u INT DEX Customise your dev setup
u INT Try a new language feature
u INT WIS Write a devlog entry
u INT Profile and speed up slow code
u INT Learn a new Git trick
r INT Ship a feature
r INT Build a small tool from scratch
r INT CHA Contribute to an open-source project
r INT Learn the basics of a new language
r INT Finish a side project milestone
r INT DEX Build a game prototype
r INT Solve a hard LeetCode problem
r INT WIS Set up CI and automated tests
r INT Add a feature to a WoW addon
r INT Get test coverage over 80% on a project
r INT DEX Build a working UI for a project
*e INT DEX Ship an update to a side project
e INT Build and deploy a web app
e INT CHA Get a pull request merged into open source
e INT DEX Finish a game jam
e INT Publish an addon or plugin for others
e INT WIS Rewrite a project the right way
*l INT CHA DEX Launch a finished project publicly
l INT DEX Release a game
l INT CHA Get 100 users or stars on something you built

[creative]
c DEX Sketch for 10 minutes
c DEX Take a photo of something beautiful
c DEX INT Practise an instrument for 15 minutes
c WIS Free-write for 10 minutes
c DEX Edit one photo
c INT WIS Jot down a creative idea
c DEX Play music just for fun
c DEX Doodle a character or creature
c DEX Colour or ink a sketch
c INT Write a haiku or short poem
u DEX Draw something from life
u DEX INT Practise an instrument for an hour
u DEX Photo walk with the camera
u INT WIS Write 500 words
u DEX Paint something
u DEX Learn a new song
u DEX INT Design something in a graphics app
u DEX Make a craft project
u DEX Make a short video
u DEX CHA Share your work online
u INT DEX Model something in 3D
u DEX Practise lettering or calligraphy
u INT DEX Build a level or map for a game
r DEX Finish a drawing or painting
r INT WIS Write 2,000 words
r DEX INT Compose or record a piece of music
r DEX Edit a short film or video
r DEX CHA Collaborate on a creative project
r DEX INT Design a poster or logo
r DEX Finish a woodworking or craft project
r INT WIS Finish a short story
r DEX INT Create a pixel-art sprite sheet
e DEX CHA Perform in front of an audience
e INT WIS Finish a long-form draft
e DEX CHA Exhibit or sell a piece of your work
e DEX Fill a whole sketchbook
e DEX INT Release a song or EP
e DEX Make a short film
l INT WIS Finish writing a novel
l DEX CHA Hold an exhibition or gig
l DEX INT Release an album or art book

[social]
c CHA Text a friend to check in
c CHA Share something that made you think of a friend
c CHA Say thank you to someone properly
c CHA Compliment someone sincerely
c CHA Dinner conversation with phones away
c CHA Message a family member
c CHA Wish someone a happy birthday
c CHA Reply to a message you've left too long
c CHA WIS Really listen without checking your phone
c CHA Send a voice message instead of a text
*u CHA Call a friend or family member
u CHA Catch up with a neighbour
u CHA DEX Write a card or letter by hand
u CHA Video call someone far away
u CHA Plan a get-together
u CHA STR Go for a walk with a friend
u CHA Play a board game or video game with others
u CHA WIS Have a meaningful conversation
u CHA Help a friend with something
u CHA Introduce two people who should know each other
u CHA Join a group chat conversation properly
*r CHA Catch up with a friend in person
r CHA Family dinner
r CHA WIS Reconnect with an old friend
r CHA Date night
r CHA Go to a party or social event
r CHA DEX Buy or make a thoughtful gift
r CHA Visit grandparents or older relatives
r CHA Join a club or group
r CHA Say yes to an invitation you'd usually skip
e CHA Host a games night
e CHA Organise a group outing
e CHA WIS Patch up a strained relationship
e CHA Make a new friend
e CHA STR Weekend trip with friends
l CHA WIS Plan a big surprise for someone you love
l CHA Organise a reunion

u CHA Schedule a call with someone overseas
r CHA Celebrate a friend's win properly
e CHA DEX Throw a birthday party

[money]
*c WIS Check the budget
c WIS Track today's spending
c WIS No-spend day
c WIS Check the bank accounts for anything odd
c WIS Move a little into savings
c WIS Skip an impulse purchase
c WIS CON Bring lunch instead of buying it
c WIS Note one money win today
c WIS Check a price before you buy
u WIS Review the week's spending
u WIS Pay the bills
u WIS Cancel an unused subscription
u WIS Sell something you don't use
u WIS INT Read about personal finance
u WIS Update the budget spreadsheet
u WIS Check your super balance
u WIS Plan a big purchase properly
u WIS CHA Negotiate a bill down
*r WIS Review budget and invoices
r WIS Switch to a cheaper provider
r WIS Full monthly money review
r WIS INT Set up an automatic savings transfer
r WIS No-spend week
r WIS Lodge your tax return
r WIS INT Make an investment plan
r WIS Pay off a debt
r WIS Consolidate or close old accounts
e WIS Build a one-month emergency fund
e WIS Pay off a credit card
e WIS INT Start investing
e WIS Save for a big goal and buy it outright
e WIS No-spend month on non-essentials
l WIS Build a six-month emergency fund
l WIS Become debt-free

c WIS Save the spare change
u WIS Compare prices before a big shop
u WIS Use a voucher or gift card before it expires
r WIS Write a savings goal plan
r WIS INT Learn how your super is invested
e WIS Hit a savings goal

[admin]
c WIS Open and sort the mail
c WIS File a document
c WIS Book an appointment
c WIS Reply to an official letter or email
c WIS Update the calendar
c WIS Back up your phone photos
c WIS Delete old files and screenshots
c WIS Charge everything before bed
c WIS Write tomorrow's to-do list
u WIS Do the grocery shop
u WIS Run three errands in one trip
u WIS Return something you borrowed
u WIS Renew a licence or registration
u WIS Back up your computer
u WIS Sort out an insurance or warranty claim
u WIS Update your passwords
u WIS Post or drop off a parcel
u WIS Pick up a prescription
u WIS CHA Make the phone call you've been avoiding
u WIS Unsubscribe from ten mailing lists
u WIS Return or exchange a purchase
r WIS Clear the admin backlog
r WIS Organise all your important documents
r WIS Renew a passport
r WIS Turn on two-factor for important accounts
r WIS Digitise a box of paperwork
r WIS Sort out a long-running bill or dispute
r WIS Update your address everywhere it matters
e WIS Write or update your will
e WIS Get every account and password organised
e WIS Clear an entire year of paperwork
l WIS Get all your life admin up to date

c WIS Clear out your wallet or bag
c WIS Pay a bill the day it arrives
u WIS Book the car registration or service
u WIS Sort out your phone or internet plan
u WIS Fill in a form you've been putting off
r WIS Make a household folder for manuals and warranties
r WIS Plan the next month in the calendar
e WIS Put every regular bill on automatic payment

[mindfulness]
c WIS Meditate for 10 minutes
c WIS Write three things you're grateful for
c WIS Five slow, deep breaths when stressed
c WIS CON Phone-free hour
c WIS Notice and name how you're feeling
c WIS CON Mindful walk without headphones
c WIS Five minutes watching the sky or the sea
c WIS Body scan before sleep
c WIS Savour a meal without screens
c WIS Set an intention for the day
*u WIS CON No social media before noon
u WIS Meditate for 20 minutes
u WIS Reflect on the week
u WIS CON Digital detox evening
u WIS Read something philosophical or spiritual
u WIS Set intentions for the week
u WIS Write a letter to your future self
u WIS CON Guided relaxation or yoga nidra
u WIS CHA Random act of kindness
u WIS Sit in silence for 15 minutes
u WIS Do nothing in a park for half an hour
r WIS Let go of a grudge
r WIS Meditate every day this week
r WIS CON Spend a full day offline
r WIS Deep reflection on your values and goals
r WIS STR Two hours walking in nature
r WIS Attend a meditation class or group
e WIS 30-day meditation streak
e WIS CON Silent retreat day
e WIS Write a personal mission statement
l WIS CON Multi-day retreat
l WIS 100 days of meditation

c WIS Mindful tea or coffee break
c WIS Name five things you can see, hear and feel
u WIS Journal about something that's bothering you
u WIS List things you're proud of
u WIS CON Ten minutes of breathing exercises
r WIS A whole day without complaining
r WIS Forgive yourself for a mistake and move on
e WIS Gratitude journal every day for a month

[hobbies]
c DEX WIS Identify a bird you saw today
c INT Play a game just for fun
c DEX Listen to an album start to finish
c INT Daily crossword or Wordle
c DEX WIS Log a sighting on your bird list
c INT WIS Read a chapter of a novel
c CHA Chat in a hobby community
*u DEX STR Go birding with the camera
u INT Gaming session with a goal in mind
u DEX INT Build part of a LEGO or model kit
u DEX Jigsaw puzzle session
u INT CHA Tabletop or board game
u DEX Try a new hobby for an hour
u DEX STR Go fishing
u WIS INT Watch a documentary
u DEX Learn a card or magic trick
u DEX Clean and maintain your camera gear
u DEX WIS Sort and tag a batch of photos
*r DEX CHA Edit and share a set of bird photos
r DEX STR Birding trip somewhere new
r DEX Finish a jigsaw puzzle
r DEX INT Finish a model kit
r INT Beat a challenging game or boss
r CHA INT Trivia night
r DEX Learn to juggle three balls
r DEX WIS Photograph a bird in flight, sharp
e DEX WIS Photograph 50 different bird species
e INT Complete a game 100%
e DEX STR Chase a rare bird reported nearby
e CHA INT Run a tabletop campaign session
*l DEX WIS Photograph a bird you've never seen before
l DEX WIS Reach 300 species on your life list
l INT Reach the top rank or max level in a game

c DEX Practise a hobby skill for ten minutes
u INT Read a hobby magazine or blog
u CHA Go to a hobby meetup
r DEX INT Start a new hobby project
r DEX CHA Enter a photo competition
e DEX Get good at a new hobby
e CHA DEX Win a competition or award

[community]
c CHA Leave a kind review for a local business
c CHA Pick up litter on your walk
c CHA Check in on a neighbour
c CHA Share a local fundraiser
c CHA Buy from a local small business
c CHA Thank a service worker properly
c CHA Leave a kind comment for a creator you enjoy
c CHA Let someone go ahead of you
u CHA WIS Donate a bag of clothes or goods
u CHA Volunteer for an hour
u CHA Donate to a cause you care about
u CHA INT Help a beginner learn something
u CHA Help a neighbour with a job
u CHA Support a friend's project or business
u CHA DEX Cook a meal for someone who needs it
u CHA Introduce yourself to a neighbour
u CHA INT Teach a kid something useful
r CHA STR Join a clean-up event
r CHA CON Give blood
r CHA Volunteer for a full day
r CHA INT Mentor someone
r CHA Attend a community meeting
r CHA Fundraise for a cause
r CHA DEX Fix something for someone for free
e CHA INT Run a free workshop for your community
e CHA Volunteer every week for a month
e CHA STR Organise a community event
e CHA CON Donate plasma or join the bone-marrow registry
l CHA Volunteer regularly for a year
l CHA WIS Start a community group or initiative

c CHA Hand in a lost item
c CHA Greet people on your walk
u CHA Write to your local representative about an issue
u CHA Offer a skill on a community noticeboard
u CHA DEX Stock a street library with books
r CHA Help run a kids' sports session
r CHA Organise a working bee
r CHA STR Help someone move house
e CHA Sponsor a child or animal for a year
e CHA INT Build a free website or tool for a charity

[adventure]
c STR WIS Explore a street you've never walked down
c WIS Try a café or shop you've never visited
c CHA Eat something you've never tried
c WIS Look up a local spot to explore
c STR WIS Take a different route on your walk
u STR WIS Day trip somewhere new
u STR WIS Bushwalk on a new trail
u CHA WIS Visit a museum or gallery
u STR Swim at the beach
u WIS Plan a trip
u STR DEX Kayak or paddleboard
u CHA WIS Go to a market or festival
u WIS DEX Watch the sunrise or sunset somewhere special
u WIS INT Go stargazing
r WIS CHA Weekend trip away
*r STR WIS Long hike somewhere new
r STR DEX Try a new adventure sport
r WIS Visit a national park
r CHA WIS Concert or live show
r STR DEX Snorkel a reef
r STR CON Overnight hike or camping trip
e STR WIS Climb a mountain
e WIS CHA Travel to another state
e STR DEX Learn to surf
e WIS CHA Travel solo somewhere new
e STR CON Ride a long-distance trail
l STR CON WIS Multi-day hike
l WIS CHA Travel overseas
l STR WIS Complete a famous long-distance walk

c WIS Visit a new spot to watch birds or clouds
c STR Walk to a lookout
u STR DEX Ride a new bike trail
u CHA Try a one-off class (pottery, dance, climbing)
u STR Swim in a river, lake or rock pool
u WIS Visit a nearby town you've never been to
r STR CON Sunrise hike
r CHA WIS Road trip with no fixed plan
r STR DEX Go horse riding
e STR DEX Go scuba diving
e WIS CHA See a natural wonder (whales, glow-worms, aurora)

[maintenance]
c DEX Fix a small thing around the house
c DEX Replace a light bulb
c DEX Tighten a loose screw or handle
c DEX Check the tyre pressure
c DEX Oil a squeaky hinge
c DEX WIS Test the smoke alarms
c DEX Top up the windscreen washer
c DEX Charge or swap batteries in the remotes
u DEX Wash the car
u DEX Check the car's oil and water
u DEX Assemble a piece of furniture
u DEX Patch a hole in the wall
u DEX Clean the BBQ
u DEX Fix a leaky tap
u DEX Sharpen the kitchen knives
u DEX STR Clean out the car
u DEX Change the air-con or vacuum filters
u DEX Sew on a button or fix a hem
u DEX Unblock a drain
r DEX Service the bike
r DEX INT Fix an electronic gadget
r DEX Get the car serviced
r DEX STR Build a shelf or storage
r DEX Re-seal the shower or bath
r DEX INT Learn a new DIY skill
r DEX Replace a tap, handle or fitting
*e DEX WIS Fix something that's been broken for ages
e DEX STR Paint a room
e DEX STR Build a piece of furniture
e DEX Restore an old piece of furniture
e DEX INT Build your own PC
l DEX STR Renovate a room
l DEX INT Build something big from scratch: deck, shed or cabin
c DEX Wipe down the car's interior
u DEX Check the spare tyre
u DEX Touch up paint scuffs
r DEX Replace a toilet seat or cistern part
r DEX STR Pressure-wash the outdoor furniture
r DEX INT Set up smart lights or plugs
e DEX STR Tile a splashback
"""
CATALOGUE = parse_catalogue(_CATALOGUE_TEXT)
_CATALOGUE_BY_TITLE = {item.title.casefold(): item for item in CATALOGUE}


def guess_category(title: str) -> Category:
    """Work out a task's category from the catalogue or the words in its title."""
    known = _CATALOGUE_BY_TITLE.get(" ".join(title.split()).casefold())
    if known is not None:
        return known.category
    words = re.findall(r"[a-z]+", title.lower())
    for category, keys in _CATEGORY_KEYWORDS.items():
        if any(word.startswith(key) for word in words for key in keys.split()):
            return category
    return Category.OTHER


SCOPE_MINE = "mine"
SCOPE_ALL = "all"
RECENT_DAYS = 30
JOURNAL_TASK_TITLE = "Keep the journal"


# =============================================================================
# Storage
# =============================================================================


def default_data_dir() -> Path:
    """Return the folder Daybook saves to on this platform."""
    override = os.environ.get("DAYBOOK_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "daybook"


SCHEMA_VERSION = 4
SCHEMA = """
CREATE TABLE IF NOT EXISTS journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT    NOT NULL,              -- ISO date the bullet is filed under
    position    REAL    NOT NULL,              -- order of bullets within the day
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS journal_by_date ON journal_entries (entry_date, position);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL CHECK (length(trim(title)) > 0),
    rarity      TEXT    NOT NULL
                        CHECK (rarity IN ('common', 'uncommon', 'rare', 'epic', 'legendary')),
    skills      TEXT    NOT NULL CHECK (length(skills) > 0),   -- e.g. 'strength,charisma'
    kind        TEXT    NOT NULL DEFAULT 'normal' CHECK (kind IN ('normal', 'journal')),
    created_at  TEXT    NOT NULL,
    archived    INTEGER NOT NULL DEFAULT 0,    -- deleted tasks are kept so earned XP stays
    category    TEXT    NOT NULL DEFAULT 'other',
    starred     INTEGER NOT NULL DEFAULT 0     -- 1 = shown in My tasks
);
CREATE INDEX IF NOT EXISTS tasks_by_category ON tasks (category);

CREATE TABLE IF NOT EXISTS logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     INTEGER NOT NULL REFERENCES tasks (id),
    day         TEXT    NOT NULL,              -- ISO date the task was done
    logged_at   TEXT    NOT NULL,
    UNIQUE (task_id, day)
);
CREATE INDEX IF NOT EXISTS logs_by_day ON logs (day);

CREATE TABLE IF NOT EXISTS awards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id      INTEGER NOT NULL REFERENCES logs (id) ON DELETE CASCADE,
    skill       TEXT    NOT NULL CHECK (skill IN ('strength', 'dexterity', 'constitution',
                                                  'intelligence', 'wisdom', 'charisma')),
    amount      INTEGER NOT NULL CHECK (amount >= 0)
);

CREATE TABLE IF NOT EXISTS settings (
    key         TEXT    PRIMARY KEY,
    value       TEXT    NOT NULL               -- JSON-encoded
);
"""


class Database:
    """The SQLite file holding journal entries, tasks, logs, XP and settings."""

    def __init__(self, path: Path) -> None:
        """Open (or create) the database at ``path``.

        A file that can't be opened is renamed out of the way rather than
        overwritten, and a notice explains what happened.
        """
        self.path = path
        self.notice: str | None = None
        path.parent.mkdir(parents=True, exist_ok=True)
        fresh = not path.exists()
        try:
            self._conn = self._connect()
        except sqlite3.DatabaseError:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            kept = path.with_name(f"daybook.unreadable-{stamp}.db")
            path.replace(kept)
            self._conn = self._connect()
            fresh = True
            self.notice = (
                f"Your database couldn't be opened, so Daybook started a new one. "
                f"The old file was kept as {kept.name}."
            )
        if fresh:
            self._import_legacy_json(path.with_name(LEGACY_JSON_NAME))

    # ----- opening and upgrading -----

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            connection.close()
            raise DaybookError("This database was made by a newer Daybook.")
        if version == 1:
            connection.execute("ALTER TABLE tasks RENAME TO tasks_v1")
        if version == 3:
            connection.execute(
                "ALTER TABLE tasks ADD COLUMN category TEXT NOT NULL DEFAULT 'other'"
            )
            connection.execute("ALTER TABLE tasks ADD COLUMN starred INTEGER NOT NULL DEFAULT 0")
        connection.executescript(SCHEMA)
        if version < SCHEMA_VERSION:
            with connection:
                if version == 1:
                    self._upgrade_from_v1(connection)
                elif version == 2:
                    self._upgrade_from_v2(connection)
                if version >= 1:
                    connection.execute(
                        "UPDATE tasks SET starred = 1 WHERE archived = 0 AND kind = 'normal'"
                    )
                self._categorise(connection)
                self._fill_catalogue(connection, fresh=version == 0)
                self._ensure_journal_task(connection)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        connection.execute("SELECT count(*) FROM tasks").fetchone()
        return connection

    @staticmethod
    def _upgrade_from_v1(connection: sqlite3.Connection) -> None:
        """Version 1 had plain to-do tasks: keep the unfinished ones as catalogue items."""
        rarity = {"high": "rare", "medium": "uncommon", "low": "common"}
        for row in connection.execute("SELECT * FROM tasks_v1 WHERE status != 'done'").fetchall():
            connection.execute(
                "INSERT INTO tasks (title, rarity, skills, created_at) VALUES (?, ?, ?, ?)",
                (
                    row["title"],
                    rarity.get(row["priority"], "common"),
                    skills_to_text(suggest_skills(row["title"]) or (Skill.WISDOM,)),
                    row["created_at"],
                ),
            )
        connection.execute("DROP TABLE tasks_v1")

    @staticmethod
    def _upgrade_from_v2(connection: sqlite3.Connection) -> None:
        """Version 2 had daily/weekly/monthly quests: carry them, their history and XP over."""
        connection.execute(
            """
            INSERT INTO tasks (id, title, rarity, skills, created_at, archived)
            SELECT q.id, q.title,
                   CASE q.cadence
                       WHEN 'daily' THEN 'common'
                       WHEN 'weekly' THEN 'uncommon'
                       WHEN 'monthly' THEN 'rare'
                       ELSE CASE q.priority WHEN 'high' THEN 'rare'
                                            WHEN 'medium' THEN 'uncommon'
                                            ELSE 'common' END
                   END,
                   q.skills, q.created_at,
                   CASE WHEN q.title = 'Write in the journal' THEN 1
                        WHEN q.cadence = 'once'
                             AND EXISTS (SELECT 1 FROM completions c WHERE c.quest_id = q.id)
                        THEN 1
                        ELSE q.archived END
            FROM quests q
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO logs (id, task_id, day, logged_at)"
            " SELECT id, quest_id, substr(completed_at, 1, 10), completed_at FROM completions"
        )
        connection.execute(
            "INSERT INTO awards (log_id, skill, amount)"
            " SELECT completion_id, skill, amount FROM xp_awards"
            " WHERE completion_id IN (SELECT id FROM logs)"
        )
        connection.executescript(
            "DROP TABLE xp_awards; DROP TABLE completions; DROP TABLE quests;"
        )

    @staticmethod
    def _categorise(connection: sqlite3.Connection) -> None:
        """Give every uncategorised task a category."""
        rows = connection.execute("SELECT id, title FROM tasks WHERE category = 'other'").fetchall()
        connection.executemany(
            "UPDATE tasks SET category = ? WHERE id = ?",
            [(guess_category(row["title"]).value, row["id"]) for row in rows],
        )

    @staticmethod
    def _fill_catalogue(connection: sqlite3.Connection, *, fresh: bool) -> None:
        """Add the built-in catalogue, skipping anything already there by name.

        On a brand-new database a starter set is put straight into My tasks.
        """
        existing = {
            row[0].casefold()
            for row in connection.execute("SELECT title FROM tasks WHERE archived = 0")
        }
        stamp = now_text()
        connection.executemany(
            "INSERT INTO tasks (title, rarity, skills, created_at, category, starred)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    item.title,
                    item.rarity.value,
                    skills_to_text(item.skills),
                    stamp,
                    item.category.value,
                    int(fresh and item.starter),
                )
                for item in CATALOGUE
                if item.title.casefold() not in existing
            ],
        )

    @staticmethod
    def _ensure_journal_task(connection: sqlite3.Connection) -> None:
        """Create the automatic journal task and credit past journal days."""
        if connection.execute("SELECT 1 FROM tasks WHERE kind = 'journal'").fetchone():
            return
        cursor = connection.execute(
            "INSERT INTO tasks (title, rarity, skills, kind, created_at)"
            " VALUES (?, 'common', ?, 'journal', ?)",
            (JOURNAL_TASK_TITLE, skills_to_text(JOURNAL_SKILLS), now_text()),
        )
        task_id = cursor.lastrowid
        for row in connection.execute(
            "SELECT entry_date, count(*) FROM journal_entries GROUP BY entry_date"
        ).fetchall():
            tier = journal_tier(row[1])
            if tier is None:
                continue
            log = connection.execute(
                "INSERT INTO logs (task_id, day, logged_at) VALUES (?, ?, ?)",
                (task_id, row[0], now_text()),
            )
            connection.executemany(
                "INSERT INTO awards (log_id, skill, amount) VALUES (?, ?, ?)",
                [(log.lastrowid, skill.value, tier.xp) for skill in JOURNAL_SKILLS],
            )

    def close(self) -> None:
        """Close the connection."""
        self._conn.close()

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._conn:
            yield self._conn

    # ----- journal -----

    @staticmethod
    def _journal_from_row(row: sqlite3.Row) -> JournalEntry:
        return JournalEntry(
            id=row["id"],
            day=date.fromisoformat(row["entry_date"]),
            text=row["text"],
            position=row["position"],
            created=datetime.fromisoformat(row["created_at"]),
            updated=datetime.fromisoformat(row["updated_at"]),
        )

    def journal_on(self, day: date) -> list[JournalEntry]:
        """Return a day's bullets in order."""
        rows = self._conn.execute(
            "SELECT * FROM journal_entries WHERE entry_date = ? ORDER BY position, id",
            (day.isoformat(),),
        )
        return [self._journal_from_row(row) for row in rows]

    def journal_entry(self, entry_id: int) -> JournalEntry | None:
        """Return one bullet, or ``None`` if it doesn't exist."""
        row = self._conn.execute(
            "SELECT * FROM journal_entries WHERE id = ?", (entry_id,)
        ).fetchone()
        return None if row is None else self._journal_from_row(row)

    def journal_counts(self) -> dict[date, int]:
        """Return how many bullets each day has."""
        rows = self._conn.execute(
            "SELECT entry_date, count(*) FROM journal_entries GROUP BY entry_date"
        )
        return {date.fromisoformat(row[0]): int(row[1]) for row in rows}

    def position_after(self, day: date, position: float) -> float | None:
        """Return the position of the bullet following ``position`` on ``day``."""
        row = self._conn.execute(
            "SELECT min(position) FROM journal_entries WHERE entry_date = ? AND position > ?",
            (day.isoformat(), position),
        ).fetchone()
        return row[0]

    def first_position(self, day: date) -> float | None:
        """Return the position of the day's first bullet."""
        row = self._conn.execute(
            "SELECT min(position) FROM journal_entries WHERE entry_date = ?", (day.isoformat(),)
        ).fetchone()
        return row[0]

    def last_position(self, day: date) -> float | None:
        """Return the position of the day's last bullet."""
        row = self._conn.execute(
            "SELECT max(position) FROM journal_entries WHERE entry_date = ?", (day.isoformat(),)
        ).fetchone()
        return row[0]

    def insert_journal(self, day: date, text: str, position: float) -> JournalEntry:
        """Store a new bullet."""
        stamp = now_text()
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO journal_entries (entry_date, position, text, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (day.isoformat(), position, text, stamp, stamp),
            )
        entry = self.journal_entry(int(cursor.lastrowid or 0))
        assert entry is not None
        return entry

    def update_journal(self, entry_id: int, text: str) -> None:
        """Change a bullet's text."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET text = ?, updated_at = ? WHERE id = ?",
                (text, now_text(), entry_id),
            )

    def move_journal(self, entry_id: int, day: date, position: float) -> None:
        """File a bullet under another date."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET entry_date = ?, position = ?, updated_at = ?"
                " WHERE id = ?",
                (day.isoformat(), position, now_text(), entry_id),
            )

    def delete_journal(self, entry_id: int) -> None:
        """Remove a bullet."""
        with self._transaction() as connection:
            connection.execute("DELETE FROM journal_entries WHERE id = ?", (entry_id,))

    # ----- tasks -----

    @staticmethod
    def _task_from_row(row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            title=row["title"],
            rarity=Rarity(row["rarity"]),
            skills=skills_from_text(row["skills"]),
            kind=TaskKind(row["kind"]),
            created=datetime.fromisoformat(row["created_at"]),
            category=Category.parse(row["category"]),
            starred=bool(row["starred"]),
        )

    def tasks(self) -> list[Task]:
        """Return every task that hasn't been deleted, oldest first."""
        rows = self._conn.execute("SELECT * FROM tasks WHERE archived = 0 ORDER BY id")
        return [self._task_from_row(row) for row in rows]

    def all_tasks(self) -> dict[int, Task]:
        """Return every task ever made, deleted ones included."""
        rows = self._conn.execute("SELECT * FROM tasks")
        return {row["id"]: self._task_from_row(row) for row in rows}

    def task(self, task_id: int) -> Task | None:
        """Return one live task, or ``None``."""
        row = self._conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND archived = 0", (task_id,)
        ).fetchone()
        return None if row is None else self._task_from_row(row)

    def journal_task(self) -> Task:
        """Return the automatic journal task."""
        row = self._conn.execute("SELECT * FROM tasks WHERE kind = 'journal' LIMIT 1").fetchone()
        if row is None:
            with self._transaction() as connection:
                self._ensure_journal_task(connection)
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE kind = 'journal' LIMIT 1"
            ).fetchone()
        return self._task_from_row(row)

    def insert_task(
        self,
        title: str,
        rarity: Rarity,
        skills: tuple[Skill, ...],
        category: Category,
        starred: bool,
    ) -> Task:
        """Store a new task."""
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks (title, rarity, skills, created_at, category, starred)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (title, rarity.value, skills_to_text(skills), now_text(), category.value,
                 int(starred)),
            )  # fmt: skip
        task = self.task(int(cursor.lastrowid or 0))
        assert task is not None
        return task

    def save_task(self, task: Task) -> None:
        """Write a changed task back."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE tasks SET title = ?, rarity = ?, skills = ?, category = ?, starred = ?"
                " WHERE id = ?",
                (task.title, task.rarity.value, skills_to_text(task.skills), task.category.value,
                 int(task.starred), task.id),  # fmt: skip
            )

    def archive_task(self, task_id: int) -> None:
        """Hide a task while keeping the XP it earned."""
        with self._transaction() as connection:
            connection.execute("UPDATE tasks SET archived = 1 WHERE id = ?", (task_id,))

    # ----- logs and XP -----

    def log_days(self) -> dict[int, set[date]]:
        """Return, for each task, the days it was logged."""
        found: dict[int, set[date]] = {}
        for row in self._conn.execute("SELECT task_id, day FROM logs"):
            found.setdefault(row["task_id"], set()).add(date.fromisoformat(row["day"]))
        return found

    def set_log(self, task_id: int, day: date, awards: dict[Skill, int]) -> None:
        """Record a task as done on ``day`` with ``awards``, replacing any earlier log.

        Empty ``awards`` just removes the log.
        """
        with self._transaction() as connection:
            connection.execute(
                "DELETE FROM logs WHERE task_id = ? AND day = ?", (task_id, day.isoformat())
            )
            if not awards:
                return
            cursor = connection.execute(
                "INSERT INTO logs (task_id, day, logged_at) VALUES (?, ?, ?)",
                (task_id, day.isoformat(), now_text()),
            )
            connection.executemany(
                "INSERT INTO awards (log_id, skill, amount) VALUES (?, ?, ?)",
                [(cursor.lastrowid, skill.value, amount) for skill, amount in awards.items()],
            )

    def delete_log(self, task_id: int, day: date) -> bool:
        """Take back a log and its XP. Returns whether there was one."""
        with self._transaction() as connection:
            cursor = connection.execute(
                "DELETE FROM logs WHERE task_id = ? AND day = ?", (task_id, day.isoformat())
            )
        return cursor.rowcount > 0

    def skill_xp(self) -> dict[Skill, int]:
        """Return the total XP earned in each skill."""
        totals = dict.fromkeys(Skill, 0)
        for row in self._conn.execute(
            "SELECT skill, sum(amount) AS total FROM awards GROUP BY skill"
        ):
            totals[Skill(row["skill"])] = int(row["total"])
        return totals

    def xp_by_day(self) -> dict[date, int]:
        """Return the XP earned on each day."""
        rows = self._conn.execute(
            "SELECT l.day, sum(a.amount) FROM logs l JOIN awards a ON a.log_id = l.id"
            " GROUP BY l.day"
        )
        return {date.fromisoformat(row[0]): int(row[1]) for row in rows}

    # ----- settings -----

    def settings(self) -> dict[str, Any]:
        """Return every stored preference."""
        rows = self._conn.execute("SELECT key, value FROM settings")
        return {row["key"]: json.loads(row["value"]) for row in rows}

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference."""
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )

    # ----- earlier versions -----

    def _import_legacy_json(self, json_path: Path) -> None:
        """Bring in data saved by the JSON-based version of Daybook."""
        if not json_path.exists():
            return
        try:
            raw = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        stamp = now_text()
        positions: dict[str, float] = {}
        rarity = {"high": "rare", "medium": "uncommon", "low": "common"}
        with self._transaction() as connection:
            for item in raw.get("entries", []):
                text = " ".join(str(item.get("text", "")).split())
                if not text or item.get("status") == "migrated":
                    continue
                day = str(item.get("day", ""))
                with contextlib.suppress(ValueError):
                    date.fromisoformat(day)
                    positions[day] = positions.get(day, 0.0) + 1
                    connection.execute(
                        "INSERT INTO journal_entries"
                        " (entry_date, position, text, created_at, updated_at)"
                        " VALUES (?, ?, ?, ?, ?)",
                        (day, positions[day], text, stamp, stamp),
                    )
            for item in raw.get("tasks", []):
                with contextlib.suppress(KeyError, TypeError):
                    if item.get("status") == "done":
                        continue
                    title = " ".join(str(item["title"]).split())
                    connection.execute(
                        "INSERT INTO tasks (title, rarity, skills, created_at) VALUES (?, ?, ?, ?)",
                        (
                            title,
                            rarity.get(str(item.get("priority")), "common"),
                            skills_to_text(suggest_skills(title) or (Skill.WISDOM,)),
                            stamp,
                        ),
                    )
            for key, value in dict(raw.get("settings", {})).items():
                connection.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (str(key), json.dumps(value)),
                )
            connection.execute("DELETE FROM logs WHERE task_id IN"
                               " (SELECT id FROM tasks WHERE kind = 'journal')")
            connection.execute("DELETE FROM tasks WHERE kind = 'journal'")
            self._ensure_journal_task(connection)
            connection.execute("UPDATE tasks SET starred = 1 WHERE category = 'other'")
            self._categorise(connection)
        with contextlib.suppress(OSError):
            json_path.replace(json_path.with_name(LEGACY_JSON_NAME + ".imported"))
        self.notice = "Your earlier Daybook data was imported into the new database."


# =============================================================================
# Service
# =============================================================================

Listener = Callable[[str], None]
TOPIC_TASKS = "tasks"
TOPIC_JOURNAL = "journal"
TOPIC_JOURNAL_XP = "journal_xp"


class Daybook:
    """The operations the UI performs. Every change is saved immediately."""

    def __init__(self, database: Database, clock: Callable[[], date] = date.today) -> None:
        """Work with ``database``; ``clock`` supplies today's date."""
        self._db = database
        self._clock = clock
        self._settings = database.settings()
        self._listeners: list[Listener] = []
        self.last_journal_outcome: tuple[JournalState, Outcome] | None = None

    @property
    def notice(self) -> str | None:
        """Return a message about how the database was opened, if any."""
        return self._db.notice

    @property
    def data_folder(self) -> Path:
        """Return the folder the database lives in."""
        return self._db.path.parent

    # ----- general -----

    def today(self) -> date:
        """Return today's date."""
        return self._clock()

    def subscribe(self, listener: Listener) -> None:
        """Call ``listener`` with a topic after every change.

        ``tasks`` means XP or the catalogue changed, ``journal_xp`` means the
        journal's bullet count (and so its XP) changed, and ``journal`` means
        bullets were edited without affecting XP.
        """
        self._listeners.append(listener)

    def _notify(self, topic: str) -> None:
        for listener in list(self._listeners):
            listener(topic)

    def setting(self, key: str, default: Any) -> Any:
        """Return a stored preference, or ``default`` if it isn't set."""
        return self._settings.get(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference. Listeners are not called."""
        if self._settings.get(key) != value:
            self._db.set_setting(key, value)
            self._settings[key] = value

    def close(self) -> None:
        """Close the database."""
        self._db.close()

    # ----- journal -----

    def journal_on(self, day: date) -> list[JournalEntry]:
        """Return a day's bullets in order."""
        return self._db.journal_on(day)

    def journal_days(self) -> set[date]:
        """Return every date that has bullets."""
        return set(self._db.journal_counts())

    def journal_state(self, day: date | None = None) -> JournalState:
        """Return how the journal is doing as a task on ``day`` (default today)."""
        day = day or self.today()
        counts = self._db.journal_counts()
        bullets = counts.get(day, 0)
        written = set(counts)
        earlier = run_ending(written, day - timedelta(days=1))
        streak = earlier + 1 if bullets else current_streak(written, day)
        return JournalState(
            day, bullets, journal_tier(bullets), next_journal_tier(bullets), streak,
            streak_bonus(earlier),
        )  # fmt: skip

    def add_journal_entry(
        self, day: date, text: str, after_id: int | None = None
    ) -> JournalEntry:
        """Add a bullet to ``day``, straight after ``after_id`` or else first."""
        clean = clean_text(text, "A bullet")
        if after_id is None:
            first = self._db.first_position(day)
            position = 1.0 if first is None else first - 1.0
        else:
            after = self._journal(after_id)
            following = self._db.position_after(day, after.position)
            position = after.position + 1.0 if following is None else (
                (after.position + following) / 2
            )
        entry = self._db.insert_journal(day, clean, position)
        self._sync_journal(day)
        return entry

    def update_journal_entry(self, entry_id: int, text: str) -> None:
        """Change what a bullet says."""
        self._journal(entry_id)
        self._db.update_journal(entry_id, clean_text(text, "A bullet"))
        self._notify(TOPIC_JOURNAL)

    def delete_journal_entry(self, entry_id: int) -> None:
        """Remove a bullet."""
        entry = self._journal(entry_id)
        self._db.delete_journal(entry_id)
        self._sync_journal(entry.day)

    def move_journal_entry(self, entry_id: int, day: date) -> None:
        """File a bullet under another date, at the end of that day."""
        entry = self._journal(entry_id)
        if entry.day == day:
            raise DaybookError("That bullet is already on that day.")
        last = self._db.last_position(day)
        self._db.move_journal(entry_id, day, 1.0 if last is None else last + 1.0)
        self._sync_journal(entry.day, notify=False)
        self._sync_journal(day)

    def copy_to_tasks(self, entry_id: int) -> Task:
        """Add a bullet to the catalogue as a common task, guessing its skills."""
        text = self._journal(entry_id).text
        return self.add_task(text, Rarity.COMMON, suggest_skills(text) or (Skill.WISDOM,))

    def _sync_journal(self, day: date, *, notify: bool = True) -> None:
        """Re-score a day's journal as a task after its bullets change."""
        task = self._db.journal_task()
        before = self._snapshot()
        state = self.journal_state(day)
        awards = dict.fromkeys(task.skills, state.reward) if state.tier else {}
        self._db.set_log(task.id, day, awards)
        outcome = self._outcome(before, awards, state.bonus_percent, state.tier, task)
        self.last_journal_outcome = (state, outcome)
        if notify:
            self._notify(TOPIC_JOURNAL_XP)

    def _journal(self, entry_id: int) -> JournalEntry:
        entry = self._db.journal_entry(entry_id)
        if entry is None:
            raise DaybookError("That bullet no longer exists.")
        return entry

    # ----- tasks -----

    def find_tasks(self, query: str = "", scope: str = SCOPE_ALL) -> list[TaskState]:
        """Search the catalogue.

        Args:
            query: Words that must all appear in the title, category or skills.
            scope: ``SCOPE_MINE`` (starred or logged in the last month),
                ``SCOPE_ALL``, or a :class:`Category` value.

        Returns:
            Matches ordered by rarity, then starred first, then by title.
        """
        today = self.today()
        days = self._db.log_days()
        recent_cutoff = today - timedelta(days=RECENT_DAYS)
        words = query.casefold().split()
        found = []
        for task in self._db.tasks():
            if task.kind is TaskKind.JOURNAL:
                continue
            logged = days.get(task.id, set())
            last = max(logged, default=None)
            if scope == SCOPE_MINE and not (task.starred or (last and last >= recent_cutoff)):
                continue
            if scope not in (SCOPE_MINE, SCOPE_ALL) and task.category.value != scope:
                continue
            if words:
                haystack = " ".join(
                    [task.title, task.category.label, task.rarity.value]
                    + [f"{skill.label} {skill.short}" for skill in task.skills]
                ).casefold()
                if not all(word in haystack for word in words):
                    continue
            found.append(
                TaskState(
                    task=task,
                    done_today=today in logged,
                    streak=current_streak(logged, today),
                    best_streak=longest_streak(logged)[0],
                    times_logged=len(logged),
                    bonus_percent=streak_bonus(run_ending(logged, today - timedelta(days=1))),
                    last_logged=last,
                )
            )
        found.sort(
            key=lambda state: (
                state.task.rarity.rank,
                not state.task.starred,
                state.task.title.casefold(),
            )
        )
        return found

    def task_states(self, query: str = "", scope: str = SCOPE_ALL) -> dict[Rarity, list[TaskState]]:
        """Return :meth:`find_tasks` results grouped by rarity."""
        grouped: dict[Rarity, list[TaskState]] = {rarity: [] for rarity in Rarity}
        for state in self.find_tasks(query, scope):
            grouped[state.task.rarity].append(state)
        return grouped

    def scope_counts(self) -> dict[str, int]:
        """Return how many tasks each browse option holds."""
        today = self.today()
        cutoff = today - timedelta(days=RECENT_DAYS)
        days = self._db.log_days()
        counts = {SCOPE_MINE: 0, SCOPE_ALL: 0} | {category.value: 0 for category in Category}
        for task in self._db.tasks():
            if task.kind is TaskKind.JOURNAL:
                continue
            counts[SCOPE_ALL] += 1
            counts[task.category.value] += 1
            logged = days.get(task.id, set())
            if task.starred or any(day >= cutoff for day in logged):
                counts[SCOPE_MINE] += 1
        return counts

    def today_summary(self) -> tuple[int, int]:
        """Return how many catalogue tasks were logged today, and today's total XP."""
        today = self.today()
        journal_id = self._db.journal_task().id
        count = sum(
            1
            for task_id, logged in self._db.log_days().items()
            if task_id != journal_id and today in logged
        )
        return count, self._db.xp_by_day().get(today, 0)

    def add_task(
        self,
        title: str,
        rarity: Rarity,
        skills: Iterable[Skill],
        category: Category | None = None,
    ) -> Task:
        """Add your own task to the catalogue; it goes straight into My tasks."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise DaybookError("Pick at least one skill for this task to train.")
        clean = clean_text(title, "A task")
        if any(task.title.casefold() == clean.casefold() for task in self._db.tasks()):
            raise DaybookError("That task is already in the catalogue. Search for it instead.")
        task = self._db.insert_task(
            clean, rarity, chosen, category or guess_category(clean), starred=True
        )
        self._notify(TOPIC_TASKS)
        return task

    def log_task(self, task_id: int) -> Outcome:
        """Mark a task done today and award its XP."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise DaybookError("The journal logs itself as you write bullets.")
        today = self.today()
        logged = self._db.log_days().get(task_id, set())
        if today in logged:
            raise DaybookError("Already logged today. It can be logged again tomorrow.")
        bonus = streak_bonus(run_ending(logged, today - timedelta(days=1)))
        before = self._snapshot()
        awards = dict.fromkeys(task.skills, with_bonus(task.rarity.xp, bonus))
        self._db.set_log(task_id, today, awards)
        outcome = self._outcome(before, awards, bonus, task.rarity, task)
        self._notify(TOPIC_TASKS)
        return outcome

    def undo_log(self, task_id: int) -> None:
        """Take back today's log of a task, and its XP."""
        task = self._task(task_id)
        if not self._db.delete_log(task.id, self.today()):
            raise DaybookError("That task isn't logged today.")
        self._notify(TOPIC_TASKS)

    def rename_task(self, task_id: int, title: str) -> None:
        """Change a task's title."""
        self._change(task_id, title=clean_text(title, "A task"))

    def set_task_rarity(self, task_id: int, rarity: Rarity) -> None:
        """Move a task to another rarity (it changes future XP only)."""
        self._change(task_id, rarity=rarity)

    def set_starred(self, task_id: int, starred: bool) -> None:
        """Add a task to My tasks, or take it off."""
        self._change(task_id, starred=starred)

    def set_task_category(self, task_id: int, category: Category) -> None:
        """Move a task to another category."""
        self._change(task_id, category=category)

    def set_task_skills(self, task_id: int, skills: Iterable[Skill]) -> None:
        """Change which skills a task trains (at least one)."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise DaybookError("A task needs at least one skill.")
        self._change(task_id, skills=chosen)

    def delete_task(self, task_id: int) -> None:
        """Remove a task from the catalogue. XP it already earned is kept."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise DaybookError("The journal task can't be deleted.")
        self._db.archive_task(task_id)
        self._notify(TOPIC_TASKS)

    def _change(self, task_id: int, **changes: Any) -> None:
        task = self._task(task_id)
        for name, value in changes.items():
            setattr(task, name, value)
        self._db.save_task(task)
        self._notify(TOPIC_TASKS)

    def _task(self, task_id: int) -> Task:
        task = self._db.task(task_id)
        if task is None:
            raise DaybookError("That task no longer exists.")
        return task

    # ----- character, streaks and records -----

    def skill_progress(self) -> dict[Skill, Progress]:
        """Return each skill's level and progress."""
        return {skill: progress_for(xp) for skill, xp in self._db.skill_xp().items()}

    def character(self) -> Progress:
        """Return the overall character level, from all XP earned."""
        return progress_for(sum(self._db.skill_xp().values()), CHARACTER_XP_SCALE)

    def records(self) -> Records:
        """Work out streaks, personal bests and totals."""
        today = self.today()
        days = self._db.log_days()
        tasks = self._db.all_tasks()
        journal_id = next(
            (task_id for task_id, task in tasks.items() if task.kind is TaskKind.JOURNAL), None
        )
        active_days = set().union(*days.values()) if days else set()
        longest, longest_end = longest_streak(active_days)

        per_day: dict[date, int] = {}
        by_rarity = dict.fromkeys(Rarity, 0)
        by_category: dict[Category, int] = {}
        for task_id, logged in days.items():
            if task_id == journal_id or task_id not in tasks:
                continue
            by_rarity[tasks[task_id].rarity] += len(logged)
            category = tasks[task_id].category
            by_category[category] = by_category.get(category, 0) + len(logged)
            for day in logged:
                per_day[day] = per_day.get(day, 0) + 1
        xp_days = self._db.xp_by_day()
        best_xp_day = max(xp_days, key=lambda day: (xp_days[day], day), default=None)
        best_task_day = max(per_day, key=lambda day: (per_day[day], day), default=None)
        counts = self._db.journal_counts()
        best_journal_day = max(counts, key=lambda day: (counts[day], day), default=None)

        live = {task.id for task in self._db.tasks()}
        top = sorted(
            (
                (tasks[task_id], longest_streak(logged)[0], current_streak(logged, today))
                for task_id, logged in days.items()
                if task_id in live
            ),
            key=lambda item: (-item[1], -item[2], item[0].title),
        )[:6]
        return Records(
            current_streak=current_streak(active_days, today),
            longest_streak=longest,
            longest_streak_end=longest_end,
            best_day_xp=xp_days.get(best_xp_day, 0) if best_xp_day else 0,
            best_day_xp_date=best_xp_day,
            best_day_tasks=per_day.get(best_task_day, 0) if best_task_day else 0,
            best_day_tasks_date=best_task_day,
            best_journal=counts.get(best_journal_day, 0) if best_journal_day else 0,
            best_journal_date=best_journal_day,
            total_logged=sum(by_rarity.values()),
            by_rarity=by_rarity,
            top_streaks=[item for item in top if item[1] >= 1],
            by_category=by_category,
            today_xp=xp_days.get(today, 0),
            today_tasks=per_day.get(today, 0),
            prior_best_xp=max((xp for day, xp in xp_days.items() if day < today), default=0),
            prior_best_tasks=max((n for day, n in per_day.items() if day < today), default=0),
        )

    def _snapshot(self) -> tuple[dict[Skill, Progress], Progress, Records]:
        return self.skill_progress(), self.character(), self.records()

    def _outcome(
        self,
        before: tuple[dict[Skill, Progress], Progress, Records],
        awards: dict[Skill, int],
        bonus: int,
        rarity: Rarity | None,
        task: Task,
    ) -> Outcome:
        skills_before, character_before, records_before = before
        skills_after, character_after, records_after = self._snapshot()
        return Outcome(
            awards=awards,
            bonus_percent=bonus,
            skill_level_ups=[
                (skill, skills_after[skill].level)
                for skill in Skill
                if skills_after[skill].level > skills_before[skill].level
            ],
            character_level_up=(
                character_after.level if character_after.level > character_before.level else None
            ),
            new_records=records_before.beaten_by(records_after),
            rarity=rarity,
            task=task,
        )


# =============================================================================
# Sound
# =============================================================================

SAMPLE_RATE = 22050
SOUND_VERSION = 1


def _tone(
    frequency: float,
    seconds: float,
    *,
    volume: float = 1.0,
    decay: float = 6.0,
    partials: tuple[tuple[float, float], ...] = ((1, 1.0), (2, 0.4), (3, 0.15), (4.2, 0.06)),
) -> list[float]:
    """Return a bell-like note: a quick attack then an exponential fade."""
    count = int(SAMPLE_RATE * seconds)
    attack = max(int(SAMPLE_RATE * 0.004), 1)
    tail = min(int(SAMPLE_RATE * 0.02), count)
    step = 2 * math.pi / SAMPLE_RATE
    samples = []
    for index in range(count):
        envelope = math.exp(-decay * index / SAMPLE_RATE) * min(index / attack, 1.0)
        if index > count - tail:
            envelope *= (count - index) / tail
        value = sum(
            amount * math.sin(step * frequency * multiple * index) for multiple, amount in partials
        )
        samples.append(volume * envelope * value)
    return samples


def _mix(parts: list[tuple[float, list[float]]]) -> list[float]:
    """Lay notes on a timeline: ``(start_seconds, samples)`` pairs."""
    length = max(int(start * SAMPLE_RATE) + len(samples) for start, samples in parts)
    mixed = [0.0] * length
    for start, samples in parts:
        offset = int(start * SAMPLE_RATE)
        for index, value in enumerate(samples):
            mixed[offset + index] += value
    return mixed


def _complete_sound() -> list[float]:
    return _mix(
        [
            (0.0, _tone(784.0, 0.22, volume=0.6, decay=10)),
            (0.075, _tone(1046.5, 0.55, decay=6)),
            (0.075, _tone(1318.5, 0.45, volume=0.5, decay=7)),
            (0.08, _tone(3136.0, 0.14, volume=0.22, decay=24, partials=((1, 1.0),))),
        ]
    )


def _level_up_sound() -> list[float]:
    notes = [523.25, 659.25, 784.0, 1046.5]
    parts = [(index * 0.085, _tone(note, 0.3, volume=0.7, decay=8)) for index, note in enumerate(notes)]
    parts += [(0.36, _tone(note, 1.05, volume=0.45, decay=3.0)) for note in (*notes, 1318.5)]
    parts += [
        (0.36, _tone(2093.0, 0.25, volume=0.2, decay=14, partials=((1, 1.0),))),
        (0.44, _tone(2637.0, 0.25, volume=0.16, decay=14, partials=((1, 1.0),))),
    ]
    return _mix(parts)


def _undo_sound() -> list[float]:
    soft = ((1, 1.0), (2, 0.2))
    return _mix(
        [
            (0.0, _tone(659.25, 0.16, volume=0.5, decay=14, partials=soft)),
            (0.07, _tone(523.25, 0.24, volume=0.5, decay=12, partials=soft)),
        ]
    )


SOUND_BUILDERS: dict[str, Callable[[], list[float]]] = {
    "complete": _complete_sound,
    "level_up": _level_up_sound,
    "undo": _undo_sound,
}


def write_wav(path: Path, samples: list[float]) -> None:
    """Save ``samples`` as a 16-bit mono WAV file, normalised to a gentle volume."""
    peak = max((abs(value) for value in samples), default=1.0) or 1.0
    scale = 0.6 * 32767 / peak
    data = array("h", (int(value * scale) for value in samples))
    if sys.byteorder == "big":
        data.byteswap()
    temporary = path.with_suffix(".tmp")
    with wave.open(str(temporary), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(data.tobytes())
    os.replace(temporary, path)


class SoundPlayer:
    """Plays the generated sound effects without blocking the window."""

    def __init__(self, folder: Path, enabled: bool = True) -> None:
        """Make sure the effect files exist in ``folder``."""
        self.enabled = enabled
        self._paths: dict[str, Path] = {}
        with contextlib.suppress(OSError):
            folder.mkdir(parents=True, exist_ok=True)
            for name, build in SOUND_BUILDERS.items():
                path = folder / f"{name}-v{SOUND_VERSION}.wav"
                if not path.exists():
                    write_wav(path, build())
                self._paths[name] = path

    def play(self, name: str) -> None:
        """Start playing an effect; does nothing if sound is off or unavailable."""
        path = self._paths.get(name)
        if not self.enabled or path is None:
            return
        with contextlib.suppress(Exception):
            if sys.platform == "win32":
                import winsound

                winsound.PlaySound(
                    str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                )
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", str(path)])  # noqa: S603, S607
            else:
                player = shutil.which("paplay") or shutil.which("aplay")
                if player:
                    subprocess.Popen(  # noqa: S603
                        [player, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )


# =============================================================================
# UI: theme and drawing helpers
# =============================================================================


@dataclass(frozen=True)
class Palette:
    """Colours for one theme, from the EduPortal design system."""

    name: str
    bg: str
    surface: str
    raised: str
    field: str
    track: str
    border: str
    shadow: str
    text: str
    muted: str
    faint: str
    hover: str
    primary: str
    primary_hover: str
    on_primary: str
    primary_soft: str
    green: str
    amber: str
    purple: str
    red: str


LIGHT = Palette(
    name="light",
    bg="#EEF1F7",
    surface="#FFFFFF",
    raised="#FFFFFF",
    field="#F5F7FB",
    track="#E9EDF4",
    border="#DDE2EB",
    shadow="#DADFEA",
    text="#0D1117",
    muted="#5B6474",
    faint="#9AA2B1",
    hover="#F1F4FE",
    primary="#4361EE",
    primary_hover="#3651D4",
    on_primary="#FFFFFF",
    primary_soft="#E4E9FD",
    green="#047857",
    amber="#B45309",
    purple="#6D28D9",
    red="#DC2626",
)
DARK = Palette(
    name="dark",
    bg="#0D1117",
    surface="#161B22",
    raised="#222A35",
    field="#0F141B",
    track="#0F141B",
    border="#2A313B",
    shadow="#07090C",
    text="#E6EDF3",
    muted="#8B949E",
    faint="#4F5866",
    hover="#1D2533",
    primary="#4361EE",
    primary_hover="#5A75F2",
    on_primary="#FFFFFF",
    primary_soft="#1E2A5A",
    green="#10B981",
    amber="#F59E0B",
    purple="#8B5CF6",
    red="#EF4444",
)


def mix(base: str, other: str, amount: float) -> str:
    """Return ``base`` blended toward ``other`` by ``amount`` (0 to 1)."""
    start = [int(base[index : index + 2], 16) for index in (1, 3, 5)]
    end = [int(other[index : index + 2], 16) for index in (1, 3, 5)]
    return "#" + "".join(
        f"{round(low + (high - low) * amount):02X}" for low, high in zip(start, end)
    )


def tint(colour: str, palette: Palette) -> str:
    """Return a soft background version of a status colour."""
    return mix(palette.surface, colour, 0.14 if palette is LIGHT else 0.22)


def rarity_colour(rarity: Rarity, palette: Palette) -> str:
    """Return the classic loot colour for a rarity, tuned to stay readable."""
    light = palette is LIGHT
    return {
        Rarity.COMMON: "#6B7280" if light else "#C9CED6",
        Rarity.UNCOMMON: "#15A030" if light else "#3FDD5C",
        Rarity.RARE: "#0070DD" if light else "#3D9BFF",
        Rarity.EPIC: "#9B30E8" if light else "#B866F5",
        Rarity.LEGENDARY: "#E06A00" if light else "#FF8C1A",
    }[rarity]


def skill_colour(skill: Skill, palette: Palette) -> str:
    """Return the colour that marks a skill."""
    light = palette is LIGHT
    return {
        Skill.STRENGTH: palette.red,
        Skill.DEXTERITY: palette.amber,
        Skill.CONSTITUTION: palette.green,
        Skill.INTELLIGENCE: palette.primary,
        Skill.WISDOM: palette.purple,
        Skill.CHARISMA: "#DB2777" if light else "#F472B6",
    }[skill]


class Fonts:
    """The fonts Daybook uses, picking the EduPortal faces when installed."""

    def __init__(self, root: tk.Misc) -> None:
        """Create the fonts for ``root``."""
        families = set(tkfont.families(root))

        def pick(*candidates: str) -> str:
            return next((name for name in candidates if name in families), "Helvetica")

        sans = pick("DM Sans", "Segoe UI", "Helvetica Neue", "DejaVu Sans")
        serif = pick("DM Serif Display", "Georgia", "DejaVu Serif")
        symbols = pick("Segoe UI Symbol", sans)
        self.body = tkfont.Font(root=root, family=sans, size=10)
        self.body_bold = tkfont.Font(root=root, family=sans, size=10, weight="bold")
        self.body_struck = tkfont.Font(root=root, family=sans, size=10, overstrike=True)
        self.small = tkfont.Font(root=root, family=sans, size=9)
        self.small_bold = tkfont.Font(root=root, family=sans, size=9, weight="bold")
        self.tiny_bold = tkfont.Font(root=root, family=sans, size=8, weight="bold")
        self.heading = tkfont.Font(root=root, family=sans, size=13, weight="bold")
        self.title = tkfont.Font(root=root, family=serif, size=22)
        self.date = tkfont.Font(root=root, family=serif, size=13)
        self.bullet = tkfont.Font(root=root, family=symbols, size=12)


class Theme:
    """A palette, the fonts, and the screen scale used to size things."""

    def __init__(self, root: tk.Misc, palette: Palette, fonts: Fonts | None = None) -> None:
        """Measure the screen and set up fonts for ``root``."""
        self.palette = palette
        self.fonts = fonts or Fonts(root)
        self.scale = max(root.winfo_fpixels("1i") / 96, 1.0)

    def px(self, value: float) -> int:
        """Convert a size at 100% scaling into pixels on this screen."""
        return int(round(value * self.scale))


def round_rect(
    canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, radius: float, **options: Any
) -> int:
    """Draw a rounded rectangle on ``canvas`` and return its item id."""
    radius = max(0.0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]  # fmt: skip
    return canvas.create_polygon(points, smooth=True, splinesteps=16, **options)


def descendants(widget: tk.Misc) -> list[tk.Misc]:
    """Return every widget inside ``widget``, at any depth."""
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(descendants(child))
    return found


def recolour(widget: tk.Misc, old: str, new: str) -> None:
    """Change the background of ``widget`` and its children from ``old`` to ``new``."""
    for item in [widget, *descendants(widget)]:
        with contextlib.suppress(tk.TclError):
            if str(item.cget("bg")).upper() == old.upper():
                item.configure(bg=new)


def contains(widget: tk.Misc, x_root: int, y_root: int) -> bool:
    """Return whether the screen point lies inside ``widget``."""
    try:
        left, top = widget.winfo_rootx(), widget.winfo_rooty()
        return left <= x_root < left + widget.winfo_width() and top <= y_root < top + (
            widget.winfo_height()
        )
    except tk.TclError:
        return False


def on_hover(widget: tk.Misc, enter: Callable[[], None], leave: Callable[[], None]) -> None:
    """Call ``enter`` and ``leave`` as the pointer crosses ``widget``'s edge.

    Moving between ``widget``'s own children doesn't count as leaving.
    """

    def handle_leave(event: tk.Event[Any]) -> None:
        if not contains(widget, event.x_root, event.y_root):
            leave()

    for item in [widget, *descendants(widget)]:
        item.bind("<Enter>", lambda _event: enter(), add="+")
        item.bind("<Leave>", handle_leave, add="+")


def wrap_to_width(label: tk.Label) -> None:
    """Make ``label`` wrap its text to whatever width it is given."""
    label.bind(
        "<Configure>",
        lambda event: label.configure(wraplength=max(event.width - 4, 40)),
    )


def screen_work_area(window: tk.Misc) -> tuple[int, int, int, int]:
    """Return the usable screen area (left, top, right, bottom), excluding the taskbar."""
    if sys.platform == "win32":

        class Rect(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        rect = Rect()
        get_work_area = 0x0030
        with contextlib.suppress(AttributeError, OSError):
            if ctypes.windll.user32.SystemParametersInfoW(get_work_area, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()


# =============================================================================
# UI: components
# =============================================================================


class Chip(tk.Canvas):
    """A rounded label or button, drawn so it looks the same on every platform."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        text: str,
        *,
        bg: str,
        fill: str,
        fg: str,
        font: tkfont.Font | None = None,
        hover_fill: str | None = None,
        outline: str | None = None,
        dot: str | None = None,
        command: Callable[[], None] | None = None,
        padx: float = 12,
        pady: float = 5,
        radius: float | None = None,
    ) -> None:
        """Create the chip; ``radius=None`` makes a full pill shape."""
        super().__init__(
            parent, bg=bg, highlightthickness=0, bd=0, cursor="hand2" if command else ""
        )
        self._theme = theme
        self._text = text
        self._fill = fill
        self._fg = fg
        self._font = font or theme.fonts.body
        self._hover_fill = hover_fill
        self._outline = outline
        self._dot = dot
        self._command = command
        self._padx = theme.px(padx)
        self._pady = theme.px(pady)
        self._radius = None if radius is None else theme.px(radius)
        self._hovering = False
        self._draw()
        if command is not None:
            self.bind("<Enter>", lambda _event: self._set_hover(True))
            self.bind("<Leave>", lambda _event: self._set_hover(False))
            self.bind("<ButtonRelease-1>", self._on_release)

    def update_style(self, **changes: Any) -> None:
        """Change any of ``text``, ``fill``, ``fg``, ``hover_fill``, ``outline``, ``dot``."""
        for key, value in changes.items():
            setattr(self, f"_{key}", value)
        self._draw()

    def _set_hover(self, hovering: bool) -> None:
        self._hovering = hovering
        self._draw()

    def _on_release(self, event: tk.Event[Any]) -> None:
        if self._command is not None and contains(self, event.x_root, event.y_root):
            self._command()

    def _draw(self) -> None:
        text_width = self._font.measure(self._text)
        dot_width = self._theme.px(13) if self._dot else 0
        width = text_width + dot_width + 2 * self._padx
        height = self._font.metrics("linespace") + 2 * self._pady
        self.configure(width=width, height=height)
        self.delete("all")
        fill = self._hover_fill if self._hovering and self._hover_fill else self._fill
        radius = height / 2 if self._radius is None else self._radius
        round_rect(self, 0, 0, width - 1, height - 1, radius, fill=fill, outline=self._outline or fill)
        x = (width - text_width - dot_width) / 2
        if self._dot:
            size = self._theme.px(3.5)
            self.create_oval(
                x, height / 2 - size, x + 2 * size, height / 2 + size, fill=self._dot, outline=""
            )
            x += dot_width
        self.create_text(x, height / 2, text=self._text, font=self._font, fill=self._fg, anchor="w")


class Panel(tk.Canvas):
    """A rounded container with an optional soft shadow. Put children in :attr:`inner`."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        fill: str,
        outline: str | None = None,
        radius: float = 14,
        padx: float = 14,
        pady: float = 14,
        shadow: bool = False,
        fit: str = "",
    ) -> None:
        """Create the panel.

        Args:
            fit: ``"y"`` sizes the height to the contents, ``"xy"`` both sizes;
                otherwise the panel fills whatever space it is given.
        """
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, height=1, width=1)
        self._fill = fill
        self._outline = outline or fill
        self._radius = theme.px(radius)
        self._padx = theme.px(padx)
        self._pady = theme.px(pady)
        self._shadow = theme.px(3) if shadow else 0
        self._shadow_colour = theme.palette.shadow
        self._fit = fit
        self.inner = tk.Frame(self, bg=fill)
        self._window = self.create_window(self._padx, self._pady, anchor="nw", window=self.inner)
        self.bind("<Configure>", self._redraw)
        if fit:
            self.inner.bind("<Configure>", self._fit_to_inner, add="+")
            self.after_idle(self._fit_to_inner)

    @property
    def fill(self) -> str:
        """Return the panel's background colour."""
        return self._fill

    def set_fill(self, colour: str) -> None:
        """Change the background colour, including children that shared it."""
        old = self._fill
        self._fill = colour
        if self._outline == old:
            self._outline = colour
        self.itemconfigure("body", fill=colour, outline=self._outline)
        recolour(self.inner, old, colour)

    def set_outline(self, colour: str) -> None:
        """Change the border colour."""
        self._outline = colour
        self.itemconfigure("body", outline=colour)

    def _fit_to_inner(self, _event: tk.Event[Any] | None = None) -> None:
        if not self.winfo_exists():
            return
        height = self.inner.winfo_reqheight() + 2 * self._pady + self._shadow
        if int(self.cget("height")) != height:
            self.configure(height=height)
        if "x" in self._fit:
            width = self.inner.winfo_reqwidth() + 2 * self._padx
            if int(self.cget("width")) != width:
                self.configure(width=width)

    def _redraw(self, event: tk.Event[Any]) -> None:
        width, height = event.width, event.height
        self.delete("shape")
        if self._shadow:
            round_rect(
                self, 1, self._shadow, width - 2, height - 1, self._radius,
                fill=self._shadow_colour, outline=self._shadow_colour, tags=("shape",),
            )  # fmt: skip
        round_rect(
            self, 0, 0, width - 1, height - 1 - self._shadow, self._radius,
            fill=self._fill, outline=self._outline, tags=("shape", "body"),
        )  # fmt: skip
        self.tag_lower("shape")
        if "x" not in self._fit:
            self.itemconfigure(self._window, width=max(width - 2 * self._padx, 1))
        if not self._fit:
            self.itemconfigure(
                self._window, height=max(height - 2 * self._pady - self._shadow, 1)
            )


class Field(Panel):
    """A rounded text box that shows grey hint text while empty."""

    def __init__(
        self, parent: tk.Misc, theme: Theme, placeholder: str, *, bg: str, width: int = 20
    ) -> None:
        """Create the box with ``placeholder`` as its hint."""
        palette = theme.palette
        super().__init__(
            parent, theme, bg=bg, fill=palette.field, outline=palette.border,
            radius=10, padx=12, pady=8, fit="y",
        )  # fmt: skip
        self._palette = palette
        self._placeholder = placeholder
        self._showing = False
        self.entry = tk.Entry(
            self.inner,
            font=theme.fonts.body,
            width=width,
            relief="flat",
            bd=0,
            highlightthickness=0,
            bg=palette.field,
            insertbackground=palette.text,
        )
        self.entry.pack(fill="x")
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Button-1>", lambda _event: self.entry.focus_set())
        self._show_placeholder()

    def value(self) -> str:
        """Return what the user typed, without the hint."""
        return "" if self._showing else self.entry.get()

    def clear(self) -> None:
        """Empty the box, showing the hint again if it doesn't have focus."""
        self.entry.delete(0, "end")
        if self.entry.focus_get() is not self.entry:
            self._show_placeholder()

    def set_value(self, text: str) -> None:
        """Replace the contents with real text (not the hint)."""
        self._showing = False
        self.entry.configure(fg=self._palette.text)
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def set_placeholder(self, text: str) -> None:
        """Change the hint text."""
        self._placeholder = text
        if self._showing:
            self.entry.delete(0, "end")
            self.entry.insert(0, text)

    def on_return(self, callback: Callable[[], None]) -> None:
        """Call ``callback`` when Enter is pressed in the box."""
        self.entry.bind("<Return>", lambda _event: callback())

    def focus_set(self) -> None:
        """Put the cursor in the box."""
        self.entry.focus_set()

    def _show_placeholder(self) -> None:
        if not self.entry.get():
            self._showing = True
            self.entry.insert(0, self._placeholder)
            self.entry.configure(fg=self._palette.faint)

    def _on_focus_in(self, _event: tk.Event[Any]) -> None:
        self.set_outline(self._palette.primary)
        if self._showing:
            self.entry.delete(0, "end")
            self._showing = False
            self.entry.configure(fg=self._palette.text)

    def _on_focus_out(self, _event: tk.Event[Any]) -> None:
        self.set_outline(self._palette.border)
        self._show_placeholder()


class Segmented(Panel):
    """A row of mutually exclusive options in a rounded track."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        options: list[tuple[str, str]],
        selected: str,
        on_change: Callable[[str], None],
        *,
        bg: str,
    ) -> None:
        """Create the control; ``options`` are ``(key, label)`` pairs."""
        palette = theme.palette
        super().__init__(
            parent, theme, bg=bg, fill=palette.track, radius=999, padx=3, pady=3, fit="xy"
        )
        self._palette = palette
        self._on_change = on_change
        self._chips: dict[str, Chip] = {}
        for key, label in options:
            chip = Chip(
                self.inner,
                theme,
                label,
                bg=palette.track,
                fill=palette.track,
                fg=palette.muted,
                font=theme.fonts.small_bold,
                command=lambda chosen=key: self._choose(chosen),
                padx=11,
                pady=4,
            )
            chip.pack(side="left")
            self._chips[key] = chip
        self.select(selected)

    def select(self, key: str) -> None:
        """Show ``key`` as the chosen option without calling back."""
        palette = self._palette
        for option, chip in self._chips.items():
            chosen = option == key
            chip.update_style(
                fill=palette.raised if chosen else palette.track,
                outline=palette.border if chosen and palette is LIGHT else None,
                fg=palette.primary if chosen else palette.muted,
                hover_fill=None if chosen else mix(palette.track, palette.text, 0.06),
            )

    def set_label(self, key: str, text: str) -> None:
        """Change one option's label."""
        self._chips[key].update_style(text=text)

    def _choose(self, key: str) -> None:
        self.select(key)
        self._on_change(key)


class ProgressBar(tk.Canvas):
    """A thin rounded bar showing progress, which can glide to a new value."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        width: float = 150,
        height: float = 6,
        colour: str | None = None,
    ) -> None:
        """Create an empty bar; ``colour`` defaults to the primary blue."""
        self._theme = theme
        self._width = theme.px(width)
        self._height = max(theme.px(height), 3)
        self._colour = colour or theme.palette.primary
        self._fraction = 0.0
        self._job: str | None = None
        super().__init__(
            parent, bg=bg, width=self._width, height=self._height, highlightthickness=0, bd=0
        )
        self._draw(0.0)

    def set(self, fraction: float) -> None:
        """Jump straight to ``fraction`` (0 to 1)."""
        self._cancel()
        self._fraction = fraction
        self._draw(fraction)

    def animate_to(self, fraction: float, *, wrapped: bool = False, duration: int = 500) -> None:
        """Glide to ``fraction``; ``wrapped`` fills to the end first (a level-up)."""
        self._cancel()
        legs = [(self._fraction, 1.0), (0.0, fraction)] if wrapped else [(self._fraction, fraction)]
        frames = max(duration // 16 // len(legs), 1)
        steps = [
            start + (end - start) * (1 - (1 - frame / frames) ** 3)
            for start, end in legs
            for frame in range(1, frames + 1)
        ]
        self._fraction = fraction
        self._play(steps)

    def _play(self, steps: list[float]) -> None:
        if not steps:
            self._job = None
            return
        self._draw(steps[0])
        self._job = self.after(16, lambda: self._play(steps[1:]))

    def _cancel(self) -> None:
        if self._job is not None:
            with contextlib.suppress(tk.TclError):
                self.after_cancel(self._job)
            self._job = None

    def _draw(self, fraction: float) -> None:
        palette = self._theme.palette
        self.delete("all")
        width, height = self._width, self._height
        round_rect(self, 0, 0, width - 1, height - 1, height / 2, fill=palette.border, outline="")
        if fraction > 0:
            filled = max(height, (width - 1) * min(fraction, 1.0))
            round_rect(self, 0, 0, filled, height - 1, height / 2, fill=self._colour, outline="")


class Orb(tk.Canvas):
    """A round completion button. Clicking it charges a ring, then calls back."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: Theme,
        *,
        bg: str,
        command: Callable[[Orb], None],
        done: bool = False,
        on_done_click: Callable[[], None] | None = None,
        size: float = 24,
        colour: str | None = None,
    ) -> None:
        """Create the orb; ``command`` receives the orb so it can :meth:`charge`.

        ``colour`` tints the ring (the task's rarity); it defaults to primary blue.
        """
        self._palette = theme.palette
        self._colour = colour or theme.palette.primary
        self._size = theme.px(size)
        self._stroke = max(theme.px(2.2), 2)
        super().__init__(
            parent,
            bg=bg,
            width=self._size,
            height=self._size,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._command = command
        self._on_done_click = on_done_click
        self.done = done
        self._charging = False
        self._draw("done" if done else "idle")
        self.bind("<Enter>", lambda _event: self._hover(True))
        self.bind("<Leave>", lambda _event: self._hover(False))
        self.bind("<ButtonRelease-1>", self._on_release)

    def charge(self, duration: int, then: Callable[[], None]) -> None:
        """Fill the ring over ``duration`` ms, show it done, then call ``then``."""
        self._charging = True
        started = time.monotonic()

        def frame() -> None:
            if not self.winfo_exists():
                then()
                return
            progress = (time.monotonic() - started) * 1000 / max(duration, 1)
            if progress >= 1:
                self.done = True
                self._charging = False
                self._draw("done")
                then()
                return
            self._draw("charging", 1 - (1 - progress) ** 2)
            self.after(16, frame)

        frame()

    def _hover(self, inside: bool) -> None:
        if not self._charging and not self.done:
            self._draw("hover" if inside else "idle")

    def _on_release(self, event: tk.Event[Any]) -> None:
        if not contains(self, event.x_root, event.y_root) or self._charging:
            return
        if self.done:
            if self._on_done_click is not None:
                self._on_done_click()
            return
        self._command(self)

    def _draw(self, state: str, progress: float = 0.0) -> None:
        palette = self._palette
        size, stroke = self._size, self._stroke
        inset = stroke / 2 + 1
        box = (inset, inset, size - inset, size - inset)
        self.delete("all")
        tick = (size * 0.3, size * 0.52, size * 0.44, size * 0.66, size * 0.71, size * 0.36)
        if state == "done":
            self.create_oval(*box, fill=palette.green, outline=palette.green, width=stroke)
            self.create_line(
                *tick, fill="#FFFFFF", width=stroke, capstyle="round", joinstyle="round"
            )
        elif state == "charging":
            self.create_oval(
                *box, fill=tint(self._colour, palette), outline=palette.border, width=stroke
            )
            self.create_arc(
                *box, start=90, extent=-359.9 * progress, style="arc",
                outline=self._colour, width=stroke + 1,
            )  # fmt: skip
        elif state == "hover":
            self.create_oval(
                *box, fill=tint(self._colour, palette), outline=self._colour, width=stroke
            )
            self.create_line(
                *tick, fill=self._colour, width=stroke, capstyle="round", joinstyle="round"
            )
        else:
            self.create_oval(*box, fill="", outline=mix(palette.faint, self._colour, 0.35), width=stroke)


class ScrollList(tk.Frame):
    """A vertically scrolling column of rows. Add rows to :attr:`inner`."""

    def __init__(self, parent: tk.Misc, bg: str) -> None:
        """Create an empty list."""
        super().__init__(parent, bg=bg)
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=16)
        self._bar = tk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self.inner = tk.Frame(self._canvas, bg=bg)
        self._window = self._canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._canvas.configure(yscrollcommand=self._bar.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        self._bar_shown = False
        self.inner.bind("<Configure>", self._on_inner_resize)
        self._canvas.bind("<Configure>", self._on_canvas_resize)

    def clear(self) -> None:
        """Remove every row."""
        for child in self.inner.winfo_children():
            child.destroy()

    def scroll(self, steps: int) -> None:
        """Scroll by ``steps`` notches of the mouse wheel, if there is overflow."""
        if self.inner.winfo_reqheight() > self._canvas.winfo_height():
            self._canvas.yview_scroll(steps * 3, "units")

    def see(self, widget: tk.Misc) -> None:
        """Scroll just enough to show ``widget`` (a row in :attr:`inner`)."""
        if not widget.winfo_exists():
            return
        self.update_idletasks()
        total = max(self.inner.winfo_height(), 1)
        view = self._canvas.winfo_height()
        top = widget.winfo_y()
        bottom = top + widget.winfo_height()
        first, last = (fraction * total for fraction in self._canvas.yview())
        if top < first:
            self._canvas.yview_moveto(top / total)
        elif bottom > last:
            self._canvas.yview_moveto(max(bottom - view, 0) / total)

    def scroll_to_top(self) -> None:
        """Jump back to the first row."""
        self._canvas.yview_moveto(0)

    def on_background_click(self, callback: Callable[[], None]) -> None:
        """Call ``callback`` when the empty space below the rows is clicked."""
        self._canvas.bind("<Button-1>", lambda _event: callback())

    def _on_inner_resize(self, _event: tk.Event[Any]) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        self._update_bar()

    def _on_canvas_resize(self, event: tk.Event[Any]) -> None:
        self._canvas.itemconfigure(self._window, width=event.width)
        self._update_bar()

    def _update_bar(self) -> None:
        """Show the scrollbar only when the rows don't fit."""
        needed = self.inner.winfo_reqheight() > self._canvas.winfo_height()
        if needed and not self._bar_shown:
            self._bar.pack(side="right", fill="y", padx=(4, 0), before=self._canvas)
        elif not needed and self._bar_shown:
            self._bar.pack_forget()
            self._canvas.yview_moveto(0)
        self._bar_shown = needed


class DatePicker(tk.Toplevel):
    """A pop-up month calendar. Closes on a pick, Escape or a click outside."""

    def __init__(
        self,
        anchor: tk.Misc,
        theme: Theme,
        *,
        selected: date | None,
        today: date,
        on_pick: Callable[[date | None], None],
        allow_clear: bool = True,
        title: str = "",
        marked: set[date] | None = None,
    ) -> None:
        """Open the calendar just below ``anchor``.

        Args:
            on_pick: Called with the chosen date, or ``None`` if cleared.
            allow_clear: Offer a "No date" button.
            title: Optional caption above the month.
            marked: Dates to flag with a small dot (days with journal bullets).
        """
        super().__init__(anchor.winfo_toplevel())
        self._theme = theme
        self._palette = palette = theme.palette
        self._fonts = theme.fonts
        self._selected = selected
        self._today = today
        self._on_pick = on_pick
        self._marked = marked or set()
        self._month = (selected or today).replace(day=1)
        self._hover: date | None = None
        self._cell = theme.px(34)
        self._closed = False

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=palette.border)
        body = tk.Frame(self, bg=palette.surface)
        body.pack(padx=1, pady=1)
        pad = theme.px(12)

        if title:
            tk.Label(
                body, text=title, font=self._fonts.small_bold, bg=palette.surface, fg=palette.muted
            ).pack(anchor="w", padx=pad, pady=(pad, 0))
        header = tk.Frame(body, bg=palette.surface)
        header.pack(fill="x", padx=pad, pady=(theme.px(8), theme.px(4)))
        self._chip(header, "‹", lambda: self._shift(-1)).pack(side="left")
        self._chip(header, "›", lambda: self._shift(1)).pack(side="right")
        self._month_label = tk.Label(
            header, font=self._fonts.body_bold, bg=palette.surface, fg=palette.text
        )
        self._month_label.pack(side="left", expand=True)

        self._grid = tk.Canvas(
            body,
            width=self._cell * 7,
            height=self._cell * 7,
            bg=palette.surface,
            highlightthickness=0,
            bd=0,
        )
        self._grid.pack(padx=pad)
        self._grid.bind("<Motion>", self._on_motion)
        self._grid.bind("<Leave>", lambda _event: self._set_hover(None))
        self._grid.bind("<ButtonRelease-1>", self._on_grid_release)

        footer = tk.Frame(body, bg=palette.surface)
        footer.pack(fill="x", padx=pad, pady=(theme.px(6), pad))
        quick = [
            ("Today", today),
            ("Tomorrow", today + timedelta(days=1)),
            ("Next week", today + timedelta(days=7)),
        ]
        for label, value in quick:
            self._chip(footer, label, lambda chosen=value: self._pick(chosen), soft=True).pack(
                side="left", padx=(0, theme.px(4))
            )
        if allow_clear:
            self._chip(footer, "No date", lambda: self._pick(None)).pack(side="right")

        self.bind("<Escape>", lambda _event: self.close())
        self.bind("<FocusOut>", self._on_focus_out)
        self._ready = False
        self.bind("<Button-1>", self._on_any_click, add="+")
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", self._on_wheel)
        self.bind("<Button-5>", self._on_wheel)
        self._draw()
        self._place_below(anchor)
        self.after(20, self._take_focus)

    def close(self) -> None:
        """Close without choosing."""
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(tk.TclError):
            self.grab_release()
        self.destroy()

    def _chip(
        self, parent: tk.Misc, text: str, command: Callable[[], None], *, soft: bool = False
    ) -> Chip:
        palette = self._palette
        return Chip(
            parent,
            self._theme,
            text,
            bg=palette.surface,
            fill=palette.primary_soft if soft else palette.surface,
            fg=palette.primary if soft else palette.text,
            font=self._fonts.small_bold,
            hover_fill=mix(palette.primary_soft, palette.primary, 0.12) if soft else palette.hover,
            command=command,
            padx=9,
            pady=4,
        )

    def _take_focus(self) -> None:
        with contextlib.suppress(tk.TclError):
            self.focus_force()
            self.grab_set()
        self.after(200, self._mark_ready)

    def _mark_ready(self) -> None:
        self._ready = True

    def _on_focus_out(self, event: tk.Event[Any]) -> None:
        """Close when the user switches to another program."""
        if self._ready and event.widget is self:
            self.after(50, self._close_if_unfocused)

    def _close_if_unfocused(self) -> None:
        if self._closed:
            return
        try:
            focused = self.focus_get()
        except (KeyError, tk.TclError):
            focused = None
        if focused is None:
            self.close()

    def _place_below(self, anchor: tk.Misc) -> None:
        self.update_idletasks()
        left, top, right, bottom = screen_work_area(self)
        width, height = self.winfo_reqwidth(), self.winfo_reqheight()
        gap = self._theme.px(6)
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() + anchor.winfo_height() + gap
        if y + height > bottom:
            y = anchor.winfo_rooty() - height - gap
        x = max(left, min(x, right - width))
        y = max(top, y)
        self.geometry(f"+{x}+{y}")

    def _shift(self, months: int) -> None:
        index = self._month.year * 12 + self._month.month - 1 + months
        self._month = date(index // 12, index % 12 + 1, 1)
        self._draw()

    def _first_cell(self) -> date:
        return self._month - timedelta(days=self._month.weekday())

    def _date_at(self, x: int, y: int) -> date | None:
        column, row = x // self._cell, y // self._cell - 1
        if not (0 <= column < 7 and 0 <= row < 6):
            return None
        return self._first_cell() + timedelta(days=row * 7 + column)

    def _draw(self) -> None:
        palette = self._palette
        canvas = self._grid
        cell = self._cell
        canvas.delete("all")
        self._month_label.configure(text=f"{self._month:%B %Y}")
        for column, name in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
            canvas.create_text(
                column * cell + cell / 2,
                cell / 2,
                text=name,
                font=self._fonts.tiny_bold,
                fill=palette.faint,
            )
        first = self._first_cell()
        inset = self._theme.px(3)
        for index in range(42):
            day = first + timedelta(days=index)
            row, column = 1 + index // 7, index % 7
            x1, y1 = column * cell + inset, row * cell + inset
            x2, y2 = x1 + cell - 2 * inset, y1 + cell - 2 * inset
            in_month = day.month == self._month.month
            colour = palette.text if in_month else palette.faint
            font = self._fonts.small
            if day == self._selected:
                round_rect(canvas, x1, y1, x2, y2, cell / 2, fill=palette.primary, outline="")
                colour, font = palette.on_primary, self._fonts.small_bold
            elif day == self._hover:
                round_rect(canvas, x1, y1, x2, y2, cell / 2, fill=palette.hover, outline="")
            if day == self._today and day != self._selected:
                round_rect(
                    canvas, x1, y1, x2, y2, cell / 2,
                    fill="", outline=palette.primary, width=max(self._theme.px(1.5), 1),
                )  # fmt: skip
                colour, font = palette.primary, self._fonts.small_bold
            middle = (y1 + y2) / 2
            canvas.create_text(
                (x1 + x2) / 2, middle - (inset * 1.4 if day in self._marked else 0),
                text=str(day.day), font=font, fill=colour,
            )  # fmt: skip
            if day in self._marked:
                size = max(self._theme.px(1.8), 1.5)
                dot = palette.on_primary if day == self._selected else palette.primary
                centre_x, centre_y = (x1 + x2) / 2, y2 - inset * 1.6
                canvas.create_oval(
                    centre_x - size, centre_y - size, centre_x + size, centre_y + size,
                    fill=dot, outline="",
                )  # fmt: skip

    def _set_hover(self, day: date | None) -> None:
        if day != self._hover:
            self._hover = day
            self._draw()

    def _on_motion(self, event: tk.Event[Any]) -> None:
        self._set_hover(self._date_at(event.x, event.y))

    def _on_grid_release(self, event: tk.Event[Any]) -> None:
        day = self._date_at(event.x, event.y)
        if day is not None:
            self._pick(day)

    def _on_any_click(self, event: tk.Event[Any]) -> None:
        if not self._closed and not contains(self, event.x_root, event.y_root):
            self.close()

    def _on_wheel(self, event: tk.Event[Any]) -> str:
        upward = event.num == 4 or getattr(event, "delta", 0) > 0
        self._shift(-1 if upward else 1)
        return "break"

    def _pick(self, day: date | None) -> None:
        self.close()
        self._on_pick(day)


# =============================================================================
# UI: bullet journal
# =============================================================================


class BulletRow:
    """One editable bullet: a dot and a text box that grows as it wraps."""

    def __init__(
        self, journal: JournalPanel, parent: tk.Misc, entry_id: int | None, text: str
    ) -> None:
        """Create the row's widgets (not yet packed)."""
        theme = journal.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.entry_id = entry_id
        self.saved_text = text
        self.save_job: str | None = None
        self.frame = tk.Frame(parent, bg=palette.surface)
        self.dot = tk.Label(
            self.frame, text="•", font=fonts.bullet, width=2, bg=palette.surface, fg=palette.primary
        )
        self.dot.pack(side="left", anchor="n")
        self.text = tk.Text(
            self.frame,
            font=fonts.body,
            height=1,
            wrap="word",
            bd=0,
            relief="flat",
            highlightthickness=0,
            padx=0,
            pady=px(3),
            bg=palette.surface,
            fg=palette.text,
            insertbackground=palette.text,
            selectbackground=palette.primary_soft,
            selectforeground=palette.text,
            undo=True,
        )
        self.text.pack(side="left", fill="x", expand=True)
        self.text.insert("1.0", text)
        self.text.edit_reset()
        self.text.bind("<Configure>", lambda _event: self.fit())

    @property
    def alive(self) -> bool:
        """Return whether the widgets still exist."""
        try:
            return bool(self.frame.winfo_exists())
        except tk.TclError:
            return False

    def value(self) -> str:
        """Return the text as typed."""
        return self.text.get("1.0", "end-1c")

    def set_value(self, text: str) -> None:
        """Replace the text."""
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.fit()

    def fit(self) -> None:
        """Make the box exactly as tall as its wrapped text."""
        if not self.alive:
            return
        result = self.text.count("1.0", "end-1c", "displaylines")
        lines = (result[0] if isinstance(result, tuple) else result) or 0
        height = int(lines) + 1
        if int(self.text.cget("height")) != height:
            self.text.configure(height=height)

    def focus(self, index: str = "end-1c") -> None:
        """Put the cursor at ``index``."""
        self.text.focus_set()
        self.text.mark_set("insert", index)
        self.text.see("insert")


class JournalPanel:
    """The right-hand card: a date's bullets, edited in place and saved as you type."""

    def __init__(self, app: App, card: tk.Frame, day: date) -> None:
        """Build the panel inside ``card`` showing ``day``."""
        self.app = app
        self.book = app.book
        self.theme = app.theme
        self.day = day
        self.rows: list[BulletRow] = []
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px

        top = tk.Frame(card, bg=palette.surface)
        top.pack(fill="x", pady=(0, px(10)))
        tk.Label(
            top, text="Journal", font=fonts.heading, bg=palette.surface, fg=palette.text
        ).pack(side="left")
        self._count = tk.Label(top, font=fonts.small, bg=palette.surface, fg=palette.faint)
        self._count.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        self._today_chip = Chip(
            top, self.theme, "Today", bg=palette.surface, fill=palette.primary_soft,
            fg=palette.primary, font=fonts.small_bold, command=self.go_today,
            padx=12, pady=5, radius=10,
        )  # fmt: skip
        self._today_chip.pack(side="right")

        nav = Panel(
            card, self.theme, bg=palette.surface, fill=palette.field, outline=palette.border,
            radius=12, padx=4, pady=4, fit="y",
        )  # fmt: skip
        nav.pack(fill="x")
        arrows = {
            "bg": palette.field, "fill": palette.field, "fg": palette.muted,
            "hover_fill": palette.hover, "font": fonts.date, "padx": 12, "pady": 3, "radius": 8,
        }  # fmt: skip
        Chip(nav.inner, self.theme, "‹", command=lambda: self.go(-1), **arrows).pack(side="left")
        Chip(nav.inner, self.theme, "›", command=lambda: self.go(1), **arrows).pack(side="right")
        self._date_chip = Chip(
            nav.inner, self.theme, "", bg=palette.field, fill=palette.field, fg=palette.text,
            hover_fill=palette.hover, font=fonts.date, command=self._pick_day,
            padx=12, pady=3, radius=8,
        )  # fmt: skip
        self._date_chip.pack(side="left", expand=True)

        tk.Label(
            card,
            text="Enter adds a bullet  ·  Right-click for more",
            font=fonts.small,
            bg=palette.surface,
            fg=palette.faint,
        ).pack(side="bottom", fill="x", pady=(px(8), 0))
        self._list = ScrollList(card, palette.surface)
        self._list.pack(fill="both", expand=True, pady=(px(12), 0))
        self._list.on_background_click(self.add_at_end)
        self._adder: tk.Frame | None = None
        self.render()

    # ----- showing a day -----

    def render(self) -> None:
        """Show the current day's bullets."""
        palette, fonts = self.theme.palette, self.theme.fonts
        self.rows = []
        self._list.clear()
        for entry in self.book.journal_on(self.day):
            self._make_row(entry.id, entry.text).frame.pack(fill="x")

        self._adder = tk.Frame(self._list.inner, bg=palette.surface, cursor="xterm")
        self._adder.pack(fill="x")
        tk.Label(
            self._adder, text="•", font=fonts.bullet, width=2, bg=palette.surface, fg=palette.faint
        ).pack(side="left", anchor="n")
        empty = not self.rows
        tk.Label(
            self._adder,
            text="Start writing…" if empty else "Add a bullet…",
            font=fonts.body,
            bg=palette.surface,
            fg=palette.faint,
            anchor="w",
        ).pack(side="left", fill="x", expand=True, pady=self.theme.px(3))
        for widget in [self._adder, *descendants(self._adder)]:
            widget.bind("<Button-1>", lambda _event: self.add_at_end())
        self._render_header()

    def _render_header(self) -> None:
        palette = self.theme.palette
        self._date_chip.update_style(text=long_date(self.day))
        on_today = self.day == self.book.today()
        self._today_chip.update_style(
            fill=palette.track if on_today else palette.primary_soft,
            fg=palette.faint if on_today else palette.primary,
            hover_fill=None if on_today else mix(palette.primary_soft, palette.primary, 0.12),
        )
        self.update_count()

    def update_count(self) -> None:
        """Refresh the bullet count beside the heading."""
        saved = sum(1 for row in self.rows if row.entry_id is not None)
        self._count.configure(text=f"{saved} bullet{'' if saved == 1 else 's'}")

    def show_day(self, day: date) -> None:
        """Save any edits, then switch to ``day``."""
        self.flush()
        self.day = day
        self.render()

    def go(self, days: int) -> None:
        """Move forward or back by ``days``."""
        self.show_day(self.day + timedelta(days=days))

    def go_today(self) -> None:
        """Show today."""
        self.show_day(self.book.today())

    def _pick_day(self) -> None:
        def jump(day: date | None) -> None:
            if day is not None:
                self.show_day(day)

        DatePicker(
            self._date_chip,
            self.theme,
            selected=self.day,
            today=self.book.today(),
            on_pick=jump,
            allow_clear=False,
            marked=self.book.journal_days(),
        )

    # ----- rows -----

    def _make_row(self, entry_id: int | None, text: str) -> BulletRow:
        row = BulletRow(self, self._list.inner, entry_id, text)
        widget = row.text
        widget.bind("<Return>", lambda _event: self._on_return(row))
        widget.bind("<KP_Enter>", lambda _event: self._on_return(row))
        widget.bind("<BackSpace>", lambda _event: self._on_backspace(row))
        widget.bind("<Up>", lambda _event: self._on_up(row))
        widget.bind("<Down>", lambda _event: self._on_down(row))
        widget.bind("<KeyRelease>", lambda _event: self._on_key_release(row))
        widget.bind("<FocusOut>", lambda _event: self._save(row, finishing=True))
        for item in (row.frame, row.dot, row.text):
            item.bind("<Button-3>", lambda event: self._menu(event, row))
        self.rows.append(row)
        return row

    def _insert_after(self, anchor: BulletRow | None, text: str = "") -> BulletRow:
        """Create an empty-or-filled row straight after ``anchor`` (or at the end)."""
        row = self._make_row(None, text)
        self.rows.remove(row)
        if anchor is None:
            self.rows.append(row)
            row.frame.pack(fill="x", before=self._adder)
        else:
            self.rows.insert(self.rows.index(anchor) + 1, row)
            row.frame.pack(fill="x", after=anchor.frame)
        if self._adder is not None:
            self._adder.winfo_children()[1].configure(text="Add a bullet…")
        row.text.after_idle(row.fit)
        return row

    def add_at_end(self) -> None:
        """Start a new bullet at the bottom (or reuse an empty one there)."""
        if self.rows and not self.rows[-1].value().strip():
            target = self.rows[-1]
        else:
            target = self._insert_after(None)
        target.focus()
        self.app.root.after_idle(lambda: self._list.see(target.frame))

    def _remove(self, row: BulletRow) -> None:
        if row in self.rows:
            self.rows.remove(row)
        if row.save_job is not None:
            with contextlib.suppress(tk.TclError):
                row.text.after_cancel(row.save_job)
        if row.alive:
            row.frame.destroy()

    def _previous_saved_id(self, row: BulletRow) -> int | None:
        for earlier in reversed(self.rows[: self.rows.index(row)]):
            if earlier.entry_id is not None:
                return earlier.entry_id
        return None

    # ----- saving -----

    def _save(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Write a row to the database.

        Args:
            finishing: The user has left the row, so an empty one is removed.
        """
        if row.save_job is not None:
            with contextlib.suppress(tk.TclError):
                row.text.after_cancel(row.save_job)
            row.save_job = None
        if not row.alive or row not in self.rows:
            return
        text = " ".join(row.value().split())
        if not text:
            if finishing:
                if row.entry_id is not None:
                    self.app.call(self.book.delete_journal_entry, row.entry_id)
                self._remove(row)
                self.update_count()
            return
        if row.entry_id is None:
            entry = self.app.call(
                self.book.add_journal_entry, self.day, text, self._previous_saved_id(row)
            )
            if entry is not None:
                row.entry_id = entry.id
                row.saved_text = text
                self.update_count()
        elif text != row.saved_text:
            if self.app.call(self.book.update_journal_entry, row.entry_id, text) is not None:
                row.saved_text = text

    def flush(self) -> None:
        """Save every row now, dropping empty ones."""
        for row in list(self.rows):
            self._save(row, finishing=True)

    # ----- keys -----

    def _on_key_release(self, row: BulletRow) -> None:
        row.fit()
        if row.save_job is not None:
            row.text.after_cancel(row.save_job)
        row.save_job = row.text.after(700, lambda: self._save(row))

    def _on_return(self, row: BulletRow) -> str:
        before = row.text.get("1.0", "insert")
        after = row.text.get("insert", "end-1c")
        if not before.strip() and not after.strip():
            return "break"
        row.set_value(before.rstrip())
        self._save(row)
        new_row = self._insert_after(row, after.lstrip())
        if after.strip():
            self._save(new_row)
        new_row.focus("1.0")
        self.app.root.after_idle(lambda: self._list.see(new_row.frame))
        return "break"

    def _on_backspace(self, row: BulletRow) -> str | None:
        if row.text.tag_ranges("sel") or row.text.compare("insert", "!=", "1.0"):
            return None
        index = self.rows.index(row)
        if index == 0:
            return "break"
        previous = self.rows[index - 1]
        join_at = len(previous.value())
        if row.value():
            previous.text.insert("end-1c", ("" if not previous.value() else " ") + row.value())
            self._save(previous)
        if row.entry_id is not None:
            self.app.call(self.book.delete_journal_entry, row.entry_id)
        self._remove(row)
        self.update_count()
        previous.fit()
        previous.focus(f"1.0+{join_at}c")
        return "break"

    def _on_up(self, row: BulletRow) -> str | None:
        on_first_line = row.text.compare("insert display linestart", "==", "1.0")
        index = self.rows.index(row)
        if on_first_line and index > 0:
            self.rows[index - 1].focus()
            return "break"
        return None

    def _on_down(self, row: BulletRow) -> str | None:
        on_last_line = row.text.compare("insert display lineend", ">=", "end-1c")
        index = self.rows.index(row)
        if on_last_line and index < len(self.rows) - 1:
            self.rows[index + 1].focus("1.0")
            return "break"
        return None

    # ----- menu -----

    def _menu(self, event: tk.Event[Any], row: BulletRow) -> None:
        self._save(row)
        menu = self.app.menu()
        if row.entry_id is not None:
            entry_id = row.entry_id
            menu.add_command(
                label="Add to the task catalogue",
                command=lambda: self._copy_to_tasks(entry_id),
            )
            menu.add_command(
                label="Move to another day…", command=lambda: self._move(event, row)
            )
            menu.add_separator()
        menu.add_command(label="Delete bullet", command=lambda: self._delete(row))
        self.app.popup(menu, event.x_root, event.y_root)

    def _copy_to_tasks(self, entry_id: int) -> None:
        task = self.app.call(self.book.copy_to_tasks, entry_id)
        if task is not None:
            skills = ", ".join(skill.label for skill in task.skills)
            self.app.say(f"Added to Common tasks, training {skills}. Right-click it to change.")

    def _move(self, event: tk.Event[Any], row: BulletRow) -> None:
        def move(day: date | None) -> None:
            if day is None or row.entry_id is None:
                return
            if self.app.call(self.book.move_journal_entry, row.entry_id, day) is not None:
                self._remove(row)
                self.update_count()
                self.app.say(f"Moved to {long_date(day)}.")

        DatePicker(
            row.frame,
            self.theme,
            selected=None,
            today=self.book.today(),
            on_pick=move,
            allow_clear=False,
            title="MOVE TO",
            marked=self.book.journal_days(),
        )

    def _delete(self, row: BulletRow) -> None:
        if row.entry_id is not None:
            self.app.call(self.book.delete_journal_entry, row.entry_id)
        self._remove(row)
        self.update_count()


# =============================================================================
# UI: character sheet
# =============================================================================


class LevelBadge(tk.Canvas):
    """A round badge showing the character's level."""

    def __init__(self, parent: tk.Misc, theme: Theme, *, bg: str, size: float = 54) -> None:
        """Create the badge at level 1."""
        self._theme = theme
        self._size = theme.px(size)
        super().__init__(
            parent, bg=bg, width=self._size, height=self._size, highlightthickness=0, bd=0
        )
        self.set(1)

    def set(self, level: int) -> None:
        """Show ``level``."""
        palette, fonts = self._theme.palette, self._theme.fonts
        size = self._size
        ring = max(self._theme.px(3), 2)
        self.delete("all")
        self.create_oval(1, 1, size - 1, size - 1, fill=palette.primary_soft, outline="")
        self.create_oval(
            ring + 1, ring + 1, size - ring - 1, size - ring - 1,
            fill=palette.primary, outline="",
        )  # fmt: skip
        self.create_text(
            size / 2, size * 0.3, text="LV", font=fonts.tiny_bold, fill=mix(palette.primary, "#FFFFFF", 0.7)
        )
        self.create_text(size / 2, size * 0.6, text=str(level), font=fonts.heading, fill="#FFFFFF")


class CharacterStrip:
    """The character sheet across the top: overall level, streak and the six skills."""

    def __init__(self, app: App, parent: tk.Misc) -> None:
        """Build the sheet inside ``parent``."""
        self._app = app
        self._book = app.book
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        panel = Panel(
            parent, theme, bg=palette.bg, fill=surface, outline=palette.border,
            radius=18, padx=18, pady=12, shadow=True, fit="y",
        )  # fmt: skip
        panel.pack(fill="x", padx=px(24), pady=(0, px(14)))
        inner = panel.inner

        hero = tk.Frame(inner, bg=surface)
        hero.pack(side="left")
        self._badge = LevelBadge(hero, theme, bg=surface)
        self._badge.pack(side="left")
        info = tk.Frame(hero, bg=surface)
        info.pack(side="left", padx=(px(12), 0))
        name_row = tk.Frame(info, bg=surface)
        name_row.pack(anchor="w")
        self._name = tk.Label(
            name_row, font=fonts.heading, bg=surface, fg=palette.text, cursor="hand2"
        )
        self._name.pack(side="left")
        self._name.bind("<Button-1>", lambda _event: self._rename())
        self._streak = Chip(
            name_row, theme, "", bg=surface, fill=tint(palette.amber, palette), fg=palette.amber,
            font=fonts.tiny_bold, padx=7, pady=2,
        )  # fmt: skip
        self._streak.pack(side="left", padx=(px(8), 0))
        self._title = tk.Label(info, font=fonts.small, bg=surface, fg=palette.muted, anchor="w")
        self._title.pack(anchor="w")
        bar_row = tk.Frame(info, bg=surface)
        bar_row.pack(anchor="w", pady=(px(5), 0))
        self._bar = ProgressBar(bar_row, theme, bg=surface, width=160, height=7)
        self._bar.pack(side="left")
        self._xp = tk.Label(bar_row, font=fonts.tiny_bold, bg=surface, fg=palette.faint)
        self._xp.pack(side="left", padx=(px(8), 0))

        tk.Frame(inner, bg=palette.border, width=1).pack(side="left", fill="y", padx=px(18))

        grid = tk.Frame(inner, bg=surface)
        grid.pack(side="left", fill="x", expand=True)
        self._skills: dict[Skill, tuple[tk.Label, ProgressBar]] = {}
        for column, skill in enumerate(Skill):
            colour = skill_colour(skill, palette)
            grid.columnconfigure(column, weight=1, uniform="skill")
            cell = tk.Frame(grid, bg=surface)
            cell.grid(row=0, column=column, sticky="ew", padx=px(5))
            top = tk.Frame(cell, bg=surface)
            top.pack(fill="x")
            Chip(
                top, theme, skill.short, bg=surface, fill=tint(colour, palette), fg=colour,
                font=fonts.tiny_bold, padx=6, pady=2,
            ).pack(side="left")  # fmt: skip
            level = tk.Label(top, font=fonts.small_bold, bg=surface, fg=palette.text)
            level.pack(side="right")
            tk.Label(
                cell, text=skill.label, font=fonts.small, bg=surface, fg=palette.muted, anchor="w"
            ).pack(fill="x", pady=(px(3), 0))
            bar = ProgressBar(cell, theme, bg=surface, width=80, height=5, colour=colour)
            bar.pack(anchor="w", pady=(px(3), 0))
            self._skills[skill] = (level, bar)
            on_hover(cell, lambda chosen=skill: self._explain(chosen), lambda: None)

        self._levels: dict[Skill, int] = {}
        self._character_level: int | None = None
        self.update(animate=False)

    def update(self, *, animate: bool = True) -> None:
        """Show the latest levels and streak, gliding the bars if ``animate``."""
        progress = self._book.skill_progress()
        for skill, (label, bar) in self._skills.items():
            current = progress[skill]
            label.configure(text=f"Lv {current.level}")
            previous = self._levels.get(skill, current.level)
            if animate:
                bar.animate_to(current.fraction, wrapped=current.level > previous)
            else:
                bar.set(current.fraction)
            self._levels[skill] = current.level

        character = self._book.character()
        streak = self._book.records().current_streak
        self._badge.set(character.level)
        self._name.configure(text=self._book.setting("character.name", "Adventurer"))
        self._streak.update_style(
            text=f"▲ {streak}-day streak" if streak else "No streak yet",
            fg=self._app.palette.amber if streak else self._app.palette.faint,
            fill=tint(self._app.palette.amber, self._app.palette) if streak
            else self._app.palette.track,
        )  # fmt: skip
        self._title.configure(
            text=f"Level {character.level} {character_title(character.level)}"
            f"  ·  {character.total:,} XP earned"
        )
        self._xp.configure(text=f"{character.into} / {character.needed} XP")
        previous_level = self._character_level or character.level
        if animate:
            self._bar.animate_to(character.fraction, wrapped=character.level > previous_level)
        else:
            self._bar.set(character.fraction)
        self._character_level = character.level

    def _explain(self, skill: Skill) -> None:
        current = self._book.skill_progress()[skill]
        self._app.say(
            f"{skill.label} grows from {skill.blurb}.  "
            f"{current.needed - current.into} XP to level {current.level + 1}."
        )

    def _rename(self) -> None:
        name = simpledialog.askstring(
            "Character name",
            "What should your character be called?",
            initialvalue=self._book.setting("character.name", "Adventurer"),
            parent=self._app.root,
        )
        if name is not None and name.strip():
            self._app.call(self._book.set_setting, "character.name", " ".join(name.split()))
            self.update(animate=False)


# =============================================================================
# UI: main window
# =============================================================================

VIEW_CATALOGUE = "catalogue"
VIEW_RECORDS = "records"
RENDER_LIMIT = 60
SECTION_LIMIT = 15


class App:
    """The full Daybook window: the task catalogue on the left, journal on the right."""

    def __init__(self, root: tk.Tk, book: Daybook) -> None:
        """Build the window around ``book``."""
        self.root = root
        self.book = book
        palette = DARK if book.setting("theme", "light") == "dark" else LIGHT
        self.theme = Theme(root, palette)
        self.sounds = SoundPlayer(book.data_folder / "sounds", bool(book.setting("sound", True)))
        self._known_today = book.today()
        self._view = VIEW_CATALOGUE
        self._collapsed = {Rarity(value) for value in book.setting("tasks.collapsed", [])}
        self._scope = str(book.setting("tasks.scope", SCOPE_MINE))
        self._new_open = False
        self._new_rarity = Rarity.COMMON
        self._new_category: Category | None = None
        self._new_skills: set[Skill] = set()
        self._skills_touched = False
        self._search_job: str | None = None
        self._logging: set[int] = set()
        self._journal_tier_seen = book.journal_state().tier
        self._mini: MiniWindow | None = None
        self._status_job: str | None = None
        self.journal: JournalPanel | None = None
        self.strip: CharacterStrip | None = None
        self._journal_badge: tk.Misc | None = None
        self._toast: tk.Misc | None = None

        px = self.theme.px
        root.title(APP_NAME)
        root.minsize(px(1000), px(640))
        root.geometry(book.setting("window", f"{px(1200)}x{px(820)}"))
        root.protocol("WM_DELETE_WINDOW", self._quit)
        root.bind_all("<MouseWheel>", self._on_wheel)
        root.bind_all("<Button-4>", self._on_wheel)
        root.bind_all("<Button-5>", self._on_wheel)
        root.bind("<Alt-Left>", lambda _event: self.journal and self.journal.go(-1))
        root.bind("<Alt-Right>", lambda _event: self.journal and self.journal.go(1))
        root.bind("<Control-t>", lambda _event: self.journal and self.journal.go_today())
        root.bind("<Control-m>", lambda _event: self.open_mini())

        book.subscribe(self._on_change)
        self._build(book.today())
        if book.notice:
            self.say(book.notice, seconds=20)
        root.after(30_000, self._tick)

    @property
    def palette(self) -> Palette:
        """Return the current colours."""
        return self.theme.palette

    @property
    def fonts(self) -> Fonts:
        """Return the fonts."""
        return self.theme.fonts

    # ----- building -----

    def _build(self, day: date) -> None:
        for child in self.root.winfo_children():
            if not isinstance(child, tk.Toplevel):
                child.destroy()
        palette, px = self.palette, self.theme.px
        self.root.configure(bg=palette.bg)
        self._build_header()
        self.strip = CharacterStrip(self, self.root)

        self._status = tk.Label(
            self.root, text="", anchor="w", font=self.fonts.small, bg=palette.bg, fg=palette.muted
        )
        self._status.pack(side="bottom", fill="x", padx=px(28), pady=(px(6), px(12)))
        body = tk.Frame(self.root, bg=palette.bg)
        body.pack(fill="both", expand=True, padx=px(24))
        body.columnconfigure(0, weight=1, uniform="panel")
        body.columnconfigure(1, weight=1, uniform="panel")
        body.rowconfigure(0, weight=1)
        tasks = self._card(body)
        tasks.grid(row=0, column=0, sticky="nsew", padx=(0, px(10)))
        journal = self._card(body)
        journal.grid(row=0, column=1, sticky="nsew", padx=(px(10), 0))
        self._build_tasks(tasks.inner)
        self.journal = JournalPanel(self, journal.inner, day)
        self.refresh_tasks(animate=False)

    def _build_header(self) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        header = tk.Frame(self.root, bg=palette.bg)
        header.pack(fill="x", padx=px(24), pady=(px(16), px(12)))
        tk.Label(header, text=APP_NAME, font=fonts.title, bg=palette.bg, fg=palette.text).pack(
            side="left"
        )
        actions = tk.Frame(header, bg=palette.bg)
        actions.pack(side="right")
        ghost = {
            "bg": palette.bg, "fill": palette.bg, "fg": palette.muted, "outline": palette.border,
            "hover_fill": palette.surface, "font": fonts.small_bold, "padx": 12, "pady": 7,
            "radius": 10,
        }  # fmt: skip
        self._sound_chip = Chip(actions, self.theme, "", command=self._toggle_sound, **ghost)
        self._sound_chip.pack(side="left", padx=(0, px(8)))
        self._paint_sound()
        dark = palette is DARK
        Chip(
            actions, self.theme, "☀  Light mode" if dark else "☾  Dark mode",
            command=self._toggle_theme, **ghost,
        ).pack(side="left", padx=(0, px(8)))  # fmt: skip
        Chip(
            actions, self.theme, "Mini view", bg=palette.bg, fill=palette.primary,
            fg=palette.on_primary, hover_fill=palette.primary_hover, font=fonts.small_bold,
            command=self.open_mini, padx=14, pady=7, radius=10,
        ).pack(side="left")  # fmt: skip

    def _build_tasks(self, card: tk.Frame) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        surface = palette.surface
        top = tk.Frame(card, bg=surface)
        top.pack(fill="x")
        tk.Label(top, text="Tasks", font=fonts.heading, bg=surface, fg=palette.text).pack(
            side="left"
        )
        self._today_label = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._today_label.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        self._views = Segmented(
            top,
            self.theme,
            [(VIEW_CATALOGUE, "Catalogue"), (VIEW_RECORDS, "Records")],
            self._view,
            self._set_view,
            bg=surface,
        )
        self._views.pack(side="right")

        self._browse_area = tk.Frame(card, bg=surface)
        search_row = tk.Frame(self._browse_area, bg=surface)
        search_row.pack(fill="x")
        total = self.book.scope_counts()[SCOPE_ALL]
        self._search = Field(search_row, self.theme, f"Search {total} tasks…", bg=surface, width=1)
        self._search.pack(side="left", fill="x", expand=True)
        self._search.entry.bind("<KeyRelease>", lambda _event: self._search_soon(), add="+")
        self._search.entry.bind("<Escape>", lambda _event: self._clear_search())
        self._search.on_return(self._render_catalogue)
        self._new_chip = Chip(
            search_row, self.theme, "＋ New task", bg=surface, fill=palette.primary_soft,
            fg=palette.primary, hover_fill=mix(palette.primary_soft, palette.primary, 0.12),
            font=fonts.small_bold, command=self._toggle_new_task, padx=12, pady=8, radius=10,
        )  # fmt: skip
        self._new_chip.pack(side="left", padx=(px(8), 0))

        filter_row = tk.Frame(self._browse_area, bg=surface)
        filter_row.pack(fill="x", pady=(px(8), 0))
        self._scope_chip = Chip(
            filter_row, self.theme, "", bg=surface, fill=palette.field, fg=palette.text,
            outline=palette.border, hover_fill=palette.hover, font=fonts.small_bold,
            command=self._choose_scope, padx=12, pady=6, radius=10,
        )  # fmt: skip
        self._scope_chip.pack(side="left")
        self._results_label = tk.Label(filter_row, font=fonts.small, bg=surface, fg=palette.faint)
        self._results_label.pack(side="left", padx=(px(10), 0))

        self._new_area = Panel(
            card, self.theme, bg=surface, fill=palette.field, outline=palette.border,
            radius=12, padx=12, pady=10, fit="y",
        )  # fmt: skip
        inner = self._new_area.inner
        tk.Label(
            inner, text="NEW TASK", font=fonts.tiny_bold, bg=palette.field, fg=palette.faint
        ).pack(anchor="w")
        self._task_input = Field(inner, self.theme, "What's the task?", bg=palette.field)
        self._task_input.pack(fill="x", pady=(px(6), 0))
        self._task_input.on_return(self._add_task)
        self._task_input.entry.bind("<KeyRelease>", lambda _event: self._suggest(), add="+")
        row = tk.Frame(inner, bg=palette.field)
        row.pack(fill="x", pady=(px(8), 0))
        picker = {
            "bg": palette.field, "fill": palette.surface, "fg": palette.text,
            "outline": palette.border, "hover_fill": palette.hover, "font": fonts.small_bold,
            "padx": 10, "pady": 6, "radius": 10,
        }  # fmt: skip
        self._category_chip = Chip(row, self.theme, "", command=self._choose_new_category, **picker)
        self._category_chip.pack(side="left", padx=(0, px(6)))
        self._rarity_chip = Chip(row, self.theme, "", command=self._choose_new_rarity, **picker)
        self._rarity_chip.pack(side="left")
        Chip(
            row, self.theme, "Add", bg=palette.field, fill=palette.primary, fg=palette.on_primary,
            hover_fill=palette.primary_hover, font=fonts.body_bold, command=self._add_task,
            padx=16, pady=6, radius=10,
        ).pack(side="right")  # fmt: skip
        skills_row = tk.Frame(inner, bg=palette.field)
        skills_row.pack(fill="x", pady=(px(8), 0))
        tk.Label(
            skills_row, text="Trains", font=fonts.small, bg=palette.field, fg=palette.muted
        ).pack(side="left", padx=(0, px(6)))
        self._skill_toggles: dict[Skill, Chip] = {}
        for skill in Skill:
            chip = Chip(
                skills_row, self.theme, skill.short, bg=palette.field, fill=palette.surface,
                fg=palette.faint, font=fonts.tiny_bold,
                command=lambda chosen=skill: self._toggle_new_skill(chosen), padx=6, pady=4,
            )  # fmt: skip
            chip.pack(side="left", padx=(0, px(3)))
            self._skill_toggles[skill] = chip
        self._paint_new_task()

        self._journal_holder = tk.Frame(card, bg=surface)
        self._hint = tk.Label(card, font=fonts.small, bg=surface, fg=palette.faint)
        self._hint.pack(side="bottom", fill="x", pady=(px(8), 0))
        self._task_list = ScrollList(card, surface)
        self._task_list.pack(fill="both", expand=True, pady=(px(12), 0))
        self._place_view_parts()

    def _card(self, parent: tk.Misc) -> Panel:
        palette = self.palette
        return Panel(
            parent, self.theme, bg=palette.bg, fill=palette.surface, outline=palette.border,
            radius=18, padx=20, pady=18, shadow=True,
        )  # fmt: skip

    def _place_view_parts(self) -> None:
        px = self.theme.px
        parts = (self._browse_area, self._new_area, self._journal_holder)
        for part in parts:
            part.pack_forget()
        if self._view == VIEW_CATALOGUE:
            self._browse_area.pack(fill="x", pady=(px(12), 0), before=self._task_list)
            if self._new_open:
                self._new_area.pack(fill="x", pady=(px(10), 0), before=self._task_list)
            self._journal_holder.pack(fill="x", pady=(px(12), 0), before=self._task_list)
            self._hint.configure(
                text="Click a circle when you've done it  ·  ☆ adds to My tasks"
                "  ·  Right-click for more"
            )
        else:
            self._hint.configure(text="Records update as you log tasks and write in the journal")

    # ----- rendering -----

    def _on_change(self, topic: str) -> None:
        if topic == TOPIC_TASKS:
            self.refresh_tasks()
        elif topic == TOPIC_JOURNAL_XP:
            self._journal_changed()

    def refresh_tasks(self, *, animate: bool = True) -> None:
        """Redraw the task side, the character sheet and the mini window."""
        if self.strip is not None:
            self.strip.update(animate=animate)
        self._render_summary()
        self._render_journal_tile()
        if self._view == VIEW_CATALOGUE:
            self._render_catalogue()
        else:
            self._render_records()
        if self._mini is not None:
            self._mini.refresh()

    def _render_summary(self) -> None:
        count, xp = self.book.today_summary()
        self._today_label.configure(
            text=f"{count} logged today  ·  +{xp:,} XP" if count or xp else "Nothing logged yet today"
        )

    def _render_journal_tile(self) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        for child in self._journal_holder.winfo_children():
            child.destroy()
        state = self.book.journal_state()
        colour = rarity_colour(state.tier, palette) if state.tier else palette.primary
        fill = tint(colour, palette)
        tile = Panel(
            self._journal_holder, self.theme, bg=palette.surface, fill=fill, outline=colour,
            radius=12, padx=12, pady=9, fit="y",
        )  # fmt: skip
        tile.pack(fill="x")
        badge = Chip(
            tile.inner, self.theme, str(state.bullets), bg=fill,
            fill=colour if state.tier else palette.surface,
            fg="#FFFFFF" if state.tier else palette.faint,
            outline=None if state.tier else palette.border, font=fonts.heading,
            padx=11, pady=3, radius=10,
        )  # fmt: skip
        badge.pack(side="left", anchor="n", padx=(0, px(12)))
        self._journal_badge = badge
        column = tk.Frame(tile.inner, bg=fill)
        column.pack(side="left", fill="x", expand=True)
        title_row = tk.Frame(column, bg=fill)
        title_row.pack(fill="x")
        tk.Label(title_row, text="Journal", font=fonts.body_bold, bg=fill, fg=palette.text).pack(
            side="left"
        )
        tk.Label(
            title_row,
            text=f"  ·  {state.tier.label} today" if state.tier else "  ·  logs itself as you write",
            font=fonts.small_bold if state.tier else fonts.small,
            bg=fill,
            fg=colour if state.tier else palette.muted,
        ).pack(side="left")
        meta = tk.Frame(column, bg=fill)
        meta.pack(fill="x", pady=(px(4), 0))
        if state.tier:
            for skill in JOURNAL_SKILLS:
                Chip(
                    meta, self.theme, f"{skill.short} +{state.reward}", bg=fill,
                    fill=skill_colour(skill, palette), fg="#FFFFFF", font=fonts.tiny_bold,
                    padx=6, pady=2,
                ).pack(side="left", padx=(0, px(6)))  # fmt: skip
        notes = []
        if state.streak >= 2:
            notes.append((f"▲ {state.streak}-day streak", palette.amber))
        upcoming = state.next_tier
        if upcoming:
            needed, rarity = upcoming
            more = needed - state.bullets
            notes.append(
                (
                    f"{more} more bullet{'s' if more != 1 else ''} for {rarity.label}"
                    f" (+{with_bonus(rarity.xp, state.bonus_percent)})",
                    palette.muted,
                )
            )
        else:
            notes.append(("Top tier reached", colour))
        for text, note_colour in notes:
            tk.Label(meta, text=text, font=fonts.small, bg=fill, fg=note_colour).pack(
                side="left", padx=(0, px(10))
            )
        for widget in [tile, *descendants(tile)]:
            widget.bind("<Button-1>", lambda _event: self.journal and self.journal.add_at_end())
            widget.configure(cursor="hand2")

    def _scope_label(self, scope: str) -> str:
        if scope == SCOPE_MINE:
            return "★ My tasks"
        if scope == SCOPE_ALL:
            return "All tasks"
        return Category.parse(scope).label

    def _render_catalogue(self) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        self._search_job = None
        listing = self._task_list
        listing.clear()
        listing.scroll_to_top()
        query = self._search.value().strip()
        states = self.book.find_tasks(query, self._scope)
        self._scope_chip.update_style(text=f"{self._scope_label(self._scope)}  ▾")
        noun = "task" if len(states) == 1 else "tasks"
        self._results_label.configure(
            text=f"{len(states)} {noun}" + (f" matching “{query}”" if query else "")
        )
        if not states:
            self._empty_results(query)
            return
        groups: dict[Rarity, list[TaskState]] = {rarity: [] for rarity in Rarity}
        for state in states:
            groups[state.task.rarity].append(state)
        limit = SECTION_LIMIT if len(states) > RENDER_LIMIT else len(states)
        for rarity in Rarity:
            if groups[rarity]:
                self._section(listing.inner, rarity, groups[rarity], limit, bool(query))

    def _empty_results(self, query: str) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        holder = tk.Frame(self._task_list.inner, bg=palette.surface)
        holder.pack(pady=px(26))
        if query:
            message = f"Nothing matches “{query}” here."
        elif self._scope == SCOPE_MINE:
            message = (
                "My tasks is empty. Search above or pick a category,\n"
                "then click ☆ on the tasks you do often."
            )
        else:
            message = "No tasks in this category yet."
        tk.Label(
            holder, text=message, font=fonts.body, bg=palette.surface, fg=palette.faint,
            justify="center",
        ).pack()  # fmt: skip
        if query and self._scope != SCOPE_ALL:
            Chip(
                holder, self.theme, "Search all tasks", bg=palette.surface, fill=palette.field,
                fg=palette.text, outline=palette.border, hover_fill=palette.hover,
                font=fonts.small_bold, command=lambda: self._set_scope(SCOPE_ALL),
                padx=12, pady=6, radius=10,
            ).pack(pady=(px(10), 0))  # fmt: skip
        if query:
            Chip(
                holder, self.theme, f"＋ Add “{query}” as a new task", bg=palette.surface,
                fill=palette.primary_soft, fg=palette.primary,
                hover_fill=mix(palette.primary_soft, palette.primary, 0.12),
                font=fonts.small_bold, command=lambda: self._open_new_task(query),
                padx=12, pady=6, radius=10,
            ).pack(pady=(px(8), 0))  # fmt: skip

    def _section(
        self, parent: tk.Frame, rarity: Rarity, states: list[TaskState], limit: int, searching: bool
    ) -> None:
        """Draw one rarity's heading and up to ``limit`` of its tiles."""
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        surface = palette.surface
        colour = rarity_colour(rarity, palette)
        folded = rarity in self._collapsed and not searching
        header = tk.Frame(parent, bg=surface, cursor="hand2")
        header.pack(fill="x", pady=(px(8), px(6)))
        arrow = "" if searching else ("▸   " if folded else "▾   ")
        tk.Label(
            header, text=f"{arrow}◆  {rarity.label.upper()}", font=fonts.small_bold, bg=surface,
            fg=colour,
        ).pack(side="left")  # fmt: skip
        tk.Label(
            header, text=f"+{rarity.xp} XP each", font=fonts.small, bg=surface, fg=palette.faint
        ).pack(side="left", padx=(px(10), 0))
        done = sum(1 for state in states if state.done_today)
        tk.Label(
            header,
            text=f"{done} done today  ·  {len(states)}" if done else str(len(states)),
            font=fonts.small_bold if done else fonts.small,
            bg=surface,
            fg=colour if done else palette.faint,
        ).pack(side="right", padx=(0, px(4)))
        if not searching:
            for widget in [header, *descendants(header)]:
                widget.bind("<Button-1>", lambda _event: self._toggle_section(rarity))
        if folded:
            return
        for state in states[:limit]:
            self._task_row(parent, state)
        hidden = len(states) - limit
        if hidden > 0:
            tk.Label(
                parent,
                text=f"+ {hidden} more {rarity.label.lower()} tasks. "
                "Search or pick a category to see them.",
                font=fonts.small, bg=surface, fg=palette.muted, anchor="w",
            ).pack(fill="x", padx=px(14), pady=(0, px(6)))  # fmt: skip

    def _task_row(self, parent: tk.Frame, state: TaskState) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        task, done = state.task, state.done_today
        surface = palette.surface
        colour = rarity_colour(task.rarity, palette)
        tile = Panel(
            parent, self.theme, bg=surface, fill=surface,
            outline=mix(palette.border, colour, 0.35), radius=12, padx=12, pady=9, fit="y",
        )  # fmt: skip
        tile.pack(fill="x", pady=(0, px(6)))
        Orb(
            tile.inner, self.theme, bg=surface, done=done, colour=colour,
            command=lambda orb: self.log_task(task, orb),
            on_done_click=lambda: self.say("Logged today. Right-click to undo."),
        ).pack(side="left", anchor="n", padx=(0, px(12)))  # fmt: skip
        star = Chip(
            tile.inner, self.theme, "★" if task.starred else "☆", bg=surface, fill=surface,
            fg=palette.amber if task.starred else palette.faint, hover_fill=palette.track,
            font=fonts.heading, command=lambda: self._toggle_star(task), padx=5, pady=0, radius=8,
        )  # fmt: skip
        star.pack(side="right", anchor="n")

        column = tk.Frame(tile.inner, bg=surface)
        column.pack(side="left", fill="x", expand=True)
        title_colour = palette.text if task.rarity is Rarity.COMMON else colour
        title = tk.Label(
            column,
            text=task.title,
            font=fonts.body_struck if done else fonts.body_bold,
            bg=surface,
            fg=palette.faint if done else title_colour,
            anchor="w",
            justify="left",
        )
        title.pack(fill="x")
        wrap_to_width(title)

        meta = tk.Frame(column, bg=surface)
        meta.pack(fill="x", pady=(px(5), 0))
        for skill in task.skills:
            skill_tone = skill_colour(skill, palette)
            Chip(
                meta, self.theme, f"{skill.short} +{state.reward}", bg=surface,
                fill=palette.track if done else tint(skill_tone, palette),
                fg=palette.faint if done else skill_tone, font=fonts.tiny_bold, padx=6, pady=2,
            ).pack(side="left", padx=(0, px(4)))  # fmt: skip
        notes: list[tuple[str, str]] = []
        if self._scope in (SCOPE_MINE, SCOPE_ALL) or self._search.value().strip():
            notes.append((task.category.label, palette.faint))
        if state.streak >= 2:
            notes.append((f"▲ {state.streak}-day streak", palette.amber))
        if not done and state.bonus_percent:
            notes.append((f"+{state.bonus_percent}% XP", palette.amber))
        if state.best_streak >= 2 and state.best_streak > state.streak:
            notes.append((f"best {state.best_streak}", palette.faint))
        if state.times_logged:
            notes.append((f"×{state.times_logged}", palette.faint))
        for text, note_colour in notes:
            tk.Label(meta, text=text, font=fonts.small, bg=surface, fg=note_colour).pack(
                side="left", padx=(px(6), 0)
            )

        on_hover(tile, lambda: tile.set_fill(palette.hover), lambda: tile.set_fill(surface))
        title.bind("<Double-Button-1>", lambda _event: self._rename_task(task))
        for widget in [tile, *descendants(tile)]:
            if not isinstance(widget, (Orb, Chip)) or widget.master is meta:
                widget.bind("<Button-3>", lambda event: self._task_menu(event, state))

    def _render_records(self) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        surface = palette.surface
        listing = self._task_list
        listing.clear()
        records = self.book.records()
        today = self.book.today()

        def when(day: date | None) -> str:
            return "—" if day is None else ("today" if day == today else short_date(day))

        ongoing = records.longest_streak and records.current_streak == records.longest_streak
        cards = [
            ("CURRENT STREAK", str(records.current_streak), "days", f"best {records.longest_streak}"),
            ("LONGEST STREAK", str(records.longest_streak), "days",
             "still going" if ongoing else f"ended {when(records.longest_streak_end)}"),
            ("BEST DAY", f"{records.best_day_xp:,}", "XP", when(records.best_day_xp_date)),
            ("BUSIEST DAY", str(records.best_day_tasks), "tasks", when(records.best_day_tasks_date)),
            ("JOURNAL BEST", str(records.best_journal), "bullets", when(records.best_journal_date)),
            ("TASKS LOGGED", f"{records.total_logged:,}", "all time",
             f"{records.by_rarity[Rarity.LEGENDARY]} legendary"),
        ]  # fmt: skip
        grid = tk.Frame(listing.inner, bg=surface)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="record")
        grid.columnconfigure(1, weight=1, uniform="record")
        for index, (label, value, unit, detail) in enumerate(cards):
            card = Panel(
                grid, self.theme, bg=surface, fill=palette.field, outline=palette.border,
                radius=14, padx=14, pady=10, fit="y",
            )  # fmt: skip
            card.grid(
                row=index // 2, column=index % 2, sticky="ew",
                padx=(0, px(6)) if index % 2 == 0 else (px(6), 0), pady=(0, px(10)),
            )  # fmt: skip
            tk.Label(
                card.inner, text=label, font=fonts.tiny_bold, bg=palette.field, fg=palette.faint
            ).pack(anchor="w")
            line = tk.Frame(card.inner, bg=palette.field)
            line.pack(anchor="w")
            tk.Label(line, text=value, font=fonts.title, bg=palette.field, fg=palette.text).pack(
                side="left"
            )
            tk.Label(line, text=" " + unit, font=fonts.small, bg=palette.field, fg=palette.muted).pack(
                side="left", anchor="s", pady=(0, px(6))
            )
            tk.Label(
                card.inner, text=detail, font=fonts.small, bg=palette.field, fg=palette.muted
            ).pack(anchor="w")

        self._records_heading(listing.inner, "TOP STREAKS")
        if not records.top_streaks:
            tk.Label(
                listing.inner, text="Log a task two days running to start a streak.",
                font=fonts.small, bg=surface, fg=palette.faint, anchor="w",
            ).pack(fill="x", padx=px(4))  # fmt: skip
        for task, best, current in records.top_streaks:
            row = tk.Frame(listing.inner, bg=surface)
            row.pack(fill="x", padx=px(4), pady=px(3))
            tone = rarity_colour(task.rarity, palette)
            tk.Label(
                row, text=task.title, font=fonts.body_bold, bg=surface,
                fg=palette.text if task.rarity is Rarity.COMMON else tone, anchor="w",
            ).pack(side="left")  # fmt: skip
            tk.Label(
                row, text=f"best {best}", font=fonts.small_bold, bg=surface, fg=palette.text
            ).pack(side="right")
            if current:
                tk.Label(
                    row, text=f"▲ now {current}   ", font=fonts.small, bg=surface,
                    fg=palette.amber,
                ).pack(side="right")  # fmt: skip

        self._records_heading(listing.inner, "LOOT TALLY")
        most = max(records.by_rarity.values()) or 1
        for rarity in reversed(Rarity):
            row = tk.Frame(listing.inner, bg=surface)
            row.pack(fill="x", padx=px(4), pady=px(3))
            tone = rarity_colour(rarity, palette)
            tk.Label(
                row, text=rarity.label, font=fonts.small_bold, bg=surface, fg=tone,
                width=11, anchor="w",
            ).pack(side="left")  # fmt: skip
            bar = ProgressBar(row, self.theme, bg=surface, width=260, height=8, colour=tone)
            bar.pack(side="left", padx=(px(6), px(10)))
            bar.set(records.by_rarity[rarity] / most)
            tk.Label(
                row, text=str(records.by_rarity[rarity]), font=fonts.small_bold, bg=surface,
                fg=palette.text,
            ).pack(side="left")  # fmt: skip
        self._render_category_tally(records)

    def _render_category_tally(self, records: Records) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        surface = palette.surface
        self._records_heading(self._task_list.inner, "FAVOURITE CATEGORIES")
        ranked = sorted(records.by_category.items(), key=lambda item: -item[1])[:6]
        if not ranked:
            tk.Label(
                self._task_list.inner, text="Log some tasks to see where your time goes.",
                font=fonts.small, bg=surface, fg=palette.faint, anchor="w",
            ).pack(fill="x", padx=px(4))  # fmt: skip
        most = ranked[0][1] if ranked else 1
        for category, count in ranked:
            row = tk.Frame(self._task_list.inner, bg=surface)
            row.pack(fill="x", padx=px(4), pady=px(3))
            tk.Label(
                row, text=category.label, font=fonts.small_bold, bg=surface, fg=palette.text,
                width=20, anchor="w",
            ).pack(side="left")  # fmt: skip
            bar = ProgressBar(row, self.theme, bg=surface, width=200, height=8)
            bar.pack(side="left", padx=(px(6), px(10)))
            bar.set(count / most)
            tk.Label(row, text=str(count), font=fonts.small_bold, bg=surface, fg=palette.text).pack(
                side="left"
            )

    def _records_heading(self, parent: tk.Misc, text: str) -> None:
        px = self.theme.px
        tk.Label(
            parent, text=text, font=self.fonts.tiny_bold, bg=self.palette.surface,
            fg=self.palette.faint, anchor="w",
        ).pack(fill="x", padx=px(4), pady=(px(14), px(6)))  # fmt: skip

    # ----- logging -----

    def log_task(self, task: Task, orb: Orb | None = None) -> None:
        """Charge up (longer for rarer tasks), then log it with sound and floating XP."""
        if task.id in self._logging:
            return
        self._logging.add(task.id)

        def finish() -> None:
            self._finish_log(task.id, orb)

        if orb is None:
            self.root.after(task.rarity.delay_ms, finish)
        else:
            orb.charge(task.rarity.delay_ms, finish)

    def _finish_log(self, task_id: int, orb: Orb | None) -> None:
        self._logging.discard(task_id)
        top, x, y = self._float_origin(orb)
        outcome = self.call(self.book.log_task, task_id)
        if outcome is None:
            self.refresh_tasks()
            return
        self._reward(outcome, top, x, y)

    def _float_origin(self, widget: tk.Misc | None) -> tuple[tk.Misc, int, int]:
        px = self.theme.px
        if widget is not None and widget.winfo_exists():
            top = widget.winfo_toplevel()
            return (
                top,
                widget.winfo_rootx() - top.winfo_rootx() + widget.winfo_width() + px(8),
                widget.winfo_rooty() - top.winfo_rooty() - px(2),
            )
        return self.root, self.root.winfo_width() // 3, px(200)

    def _reward(self, outcome: Outcome, top: tk.Misc, x: int, y: int) -> None:
        self.sounds.play("level_up" if outcome.celebrated else "complete")
        self._float_awards(top, x, y, outcome)
        if outcome.celebrated:
            self.root.after(250, lambda: self._celebrate(top, outcome))

    def _journal_changed(self) -> None:
        """Light refresh after bullets change; reward the journal reaching a rarer tier."""
        if self.strip is not None:
            self.strip.update(animate=True)
        self._render_summary()
        self._render_journal_tile()
        if self._view == VIEW_RECORDS:
            self._render_records()
        if self._mini is not None:
            self._mini.refresh()
        latest = self.book.last_journal_outcome
        if latest is None:
            return
        state, outcome = latest
        if state.day != self.book.today():
            return
        seen = self._journal_tier_seen
        self._journal_tier_seen = state.tier
        if state.tier is not None and (seen is None or state.tier.rank > seen.rank):
            top, x, y = self._float_origin(self._journal_badge)
            self._reward(outcome, top, x, y)
            self.say(f"Journal reached {state.tier.label} today.")

    def _float_awards(self, top: tk.Misc, x: int, y: int, outcome: Outcome) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        holder = tk.Frame(top, bg=palette.surface)
        for skill, amount in outcome.awards.items():
            Chip(
                holder, self.theme, f"+{amount} {skill.short}", bg=palette.surface,
                fill=skill_colour(skill, palette), fg="#FFFFFF", font=fonts.small_bold,
                padx=8, pady=3,
            ).pack(side="left", padx=(0, px(4)))  # fmt: skip
        if outcome.bonus_percent:
            Chip(
                holder, self.theme, f"streak +{outcome.bonus_percent}%", bg=palette.surface,
                fill=tint(palette.amber, palette), fg=palette.amber, font=fonts.small_bold,
                padx=8, pady=3,
            ).pack(side="left")  # fmt: skip
        holder.place(x=x, y=y)
        started, duration, rise = time.monotonic(), 0.8, px(36)

        def step() -> None:
            if not holder.winfo_exists():
                return
            progress = (time.monotonic() - started) / duration
            if progress >= 1:
                holder.destroy()
                return
            holder.place_configure(y=int(y - rise * (1 - (1 - progress) ** 3)))
            holder.after(16, step)

        step()

    def _celebrate(self, top: tk.Misc, outcome: Outcome) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        headings, lines = [], []
        if outcome.character_level_up:
            level = outcome.character_level_up
            lines.append(f"You are now level {level}  ·  {character_title(level)}")
        lines += [f"{skill.label} reached level {level}" for skill, level in outcome.skill_level_ups]
        if lines:
            headings.append("LEVEL UP")
        if outcome.new_records:
            headings.append("NEW RECORD")
            lines += outcome.new_records
        fill = palette.primary
        if outcome.rarity in (Rarity.EPIC, Rarity.LEGENDARY) and outcome.task is not None:
            fill = rarity_colour(outcome.rarity, palette)
            headings.insert(0, outcome.rarity.label.upper())
            lines.insert(0, outcome.task.title)
        if not lines:
            return
        if self._toast is not None and self._toast.winfo_exists():
            self._toast.destroy()
        toast = Panel(
            top, self.theme, bg=palette.bg, fill=fill, radius=16,
            padx=26, pady=12, shadow=True, fit="xy",
        )  # fmt: skip
        tk.Label(
            toast.inner, text="  ·  ".join(headings), font=fonts.tiny_bold, bg=fill,
            fg=mix(fill, "#FFFFFF", 0.75),
        ).pack()  # fmt: skip
        for line in lines:
            tk.Label(toast.inner, text=line, font=fonts.body_bold, bg=fill, fg="#FFFFFF").pack()
        toast.place(relx=0.5, y=px(14), anchor="n")
        toast.tk.call("raise", str(toast))
        toast.after(3200, toast.destroy)
        self._toast = toast

    def _undo(self, task_id: int) -> None:
        if self.call(self.book.undo_log, task_id) is not None:
            self.sounds.play("undo")
            self.say("Log undone; its XP was taken back.")

    # ----- menus -----

    def menu(self) -> tk.Menu:
        """Return an empty pop-up menu in the current theme."""
        palette = self.palette
        return tk.Menu(
            self.root,
            tearoff=False,
            font=self.fonts.body,
            bg=palette.surface,
            fg=palette.text,
            activebackground=palette.primary,
            activeforeground=palette.on_primary,
            selectcolor=palette.primary,
            bd=0,
        )

    def popup(self, menu: tk.Menu, x: int, y: int) -> None:
        """Show ``menu`` at the screen point ``(x, y)``."""
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _rarity_items(self, menu: tk.Menu, current: Rarity, choose: Callable[[Rarity], object]) -> None:
        for rarity in Rarity:
            mark = "✓  " if rarity is current else "     "
            menu.add_command(
                label=f"{mark}{rarity.label}  (+{rarity.xp} XP)",
                foreground=rarity_colour(rarity, self.palette),
                command=lambda chosen=rarity: choose(chosen),
            )

    def _task_menu(self, event: tk.Event[Any], state: TaskState) -> None:
        task = state.task
        menu = self.menu()
        if state.done_today:
            menu.add_command(label="Undo today's log", command=lambda: self._undo(task.id))
        else:
            menu.add_command(label="Log it now", command=lambda: self.log_task(task))
        menu.add_separator()
        rarity_menu = self.menu()
        self._rarity_items(
            rarity_menu, task.rarity,
            lambda chosen: self.call(self.book.set_task_rarity, task.id, chosen),
        )  # fmt: skip
        menu.add_cascade(label="Rarity", menu=rarity_menu)
        skills_menu = self.menu()
        variables = []
        for skill in Skill:
            variable = tk.BooleanVar(master=self.root, value=skill in task.skills)
            variables.append(variable)
            skills_menu.add_checkbutton(
                label=f"{skill.short}   {skill.label}",
                variable=variable,
                command=lambda chosen=skill: self.call(
                    self.book.set_task_skills, task.id, set(task.skills) ^ {chosen}
                ),
            )
        skills_menu.variables = variables  # type: ignore[attr-defined]
        menu.add_cascade(label="Skills", menu=skills_menu)
        category_menu = self.menu()
        for category in Category:
            mark = "✓  " if category is task.category else "     "
            category_menu.add_command(
                label=mark + category.label,
                command=lambda chosen=category: self.call(
                    self.book.set_task_category, task.id, chosen
                ),
            )
        menu.add_cascade(label="Category", menu=category_menu)
        menu.add_command(
            label="Remove from My tasks" if task.starred else "Add to My tasks",
            command=lambda: self._toggle_star(task),
        )
        menu.add_command(label="Rename…", command=lambda: self._rename_task(task))
        menu.add_separator()
        menu.add_command(label="Delete from catalogue", command=lambda: self._delete_task(task))
        self.popup(menu, event.x_root, event.y_root)

    # ----- actions -----

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems in the status bar.

        Returns:
            The operation's result, or ``None`` if it failed. Operations that
            return nothing give back ``True`` on success.
        """
        try:
            result = operation(*args)
        except DaybookError as error:
            self.say(str(error), error=True)
            self.root.bell()
            return None
        except (OSError, sqlite3.Error) as error:
            self.say(f"Couldn't save: {error}", error=True, seconds=20)
            return None
        return True if result is None else result  # type: ignore[return-value]

    def _set_view(self, view: str) -> None:
        self._view = view
        self._place_view_parts()
        self.refresh_tasks(animate=False)

    def _toggle_section(self, rarity: Rarity) -> None:
        self._collapsed ^= {rarity}
        self.call(
            self.book.set_setting,
            "tasks.collapsed",
            [item.value for item in Rarity if item in self._collapsed],
        )
        self._render_catalogue()

    def _search_soon(self) -> None:
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(220, self._render_catalogue)

    def _clear_search(self) -> None:
        self._search.clear()
        self._render_catalogue()

    def _choose_scope(self) -> None:
        counts = self.book.scope_counts()
        menu = self.menu()
        for scope in (SCOPE_MINE, SCOPE_ALL):
            mark = "✓  " if scope == self._scope else "     "
            menu.add_command(
                label=f"{mark}{self._scope_label(scope)}  ({counts[scope]})",
                command=lambda chosen=scope: self._set_scope(chosen),
            )
        menu.add_separator()
        for category in Category:
            if not counts[category.value]:
                continue
            mark = "✓  " if category.value == self._scope else "     "
            menu.add_command(
                label=f"{mark}{category.label}  ({counts[category.value]})",
                command=lambda chosen=category.value: self._set_scope(chosen),
            )
        widget = self._scope_chip
        self.popup(menu, widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    def _set_scope(self, scope: str) -> None:
        self._scope = scope
        self.call(self.book.set_setting, "tasks.scope", scope)
        self._render_catalogue()

    def _toggle_star(self, task: Task) -> None:
        self.call(self.book.set_starred, task.id, not task.starred)
        self.say(
            f"Removed “{task.title}” from My tasks." if task.starred
            else f"Added “{task.title}” to My tasks."
        )  # fmt: skip

    def _toggle_new_task(self) -> None:
        if self._new_open:
            self._new_open = False
            self._place_view_parts()
        else:
            self._open_new_task(self._search.value().strip())

    def _open_new_task(self, title: str = "") -> None:
        self._new_open = True
        self._place_view_parts()
        if title:
            self._task_input.set_value(title)
            self._suggest()
        self._task_input.focus_set()
        self._task_input.entry.icursor("end")

    def _choose_new_rarity(self) -> None:
        menu = self.menu()
        self._rarity_items(menu, self._new_rarity, self._set_new_rarity)
        widget = self._rarity_chip
        self.popup(menu, widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    def _set_new_rarity(self, rarity: Rarity) -> None:
        self._new_rarity = rarity
        self._paint_new_task()

    def _choose_new_category(self) -> None:
        menu = self.menu()
        current = self._new_category_or_guess()
        for category in Category:
            mark = "✓  " if category is current else "     "
            menu.add_command(
                label=mark + category.label,
                command=lambda chosen=category: self._set_new_category(chosen),
            )
        widget = self._category_chip
        self.popup(menu, widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    def _set_new_category(self, category: Category) -> None:
        self._new_category = category
        self._paint_new_task()

    def _new_category_or_guess(self) -> Category:
        if self._new_category is not None:
            return self._new_category
        if self._scope not in (SCOPE_MINE, SCOPE_ALL):
            return Category.parse(self._scope)
        return guess_category(self._task_input.value())

    def _paint_new_task(self) -> None:
        colour = rarity_colour(self._new_rarity, self.palette)
        self._rarity_chip.update_style(
            text=f"{self._new_rarity.label}  ▾", dot=colour, fg=colour
        )
        self._category_chip.update_style(text=f"{self._new_category_or_guess().label}  ▾")
        self._paint_skill_toggles()

    def _suggest(self) -> None:
        if not self._skills_touched:
            self._new_skills = set(suggest_skills(self._task_input.value()))
        self._paint_new_task()

    def _toggle_new_skill(self, skill: Skill) -> None:
        self._skills_touched = True
        self._new_skills ^= {skill}
        self._paint_skill_toggles()

    def _paint_skill_toggles(self) -> None:
        palette = self.palette
        for skill, chip in self._skill_toggles.items():
            colour = skill_colour(skill, palette)
            chosen = skill in self._new_skills
            chip.update_style(
                fill=tint(colour, palette) if chosen else palette.surface,
                fg=colour if chosen else palette.faint,
                outline=colour if chosen else palette.border,
                hover_fill=None if chosen else palette.hover,
            )

    def _add_task(self) -> None:
        added = self.call(
            self.book.add_task,
            self._task_input.value(),
            self._new_rarity,
            self._new_skills,
            self._new_category_or_guess(),
        )
        if added is not None:
            self.say(f"Added “{added.title}” to {added.category.label} and My tasks.")
            self._task_input.entry.delete(0, "end")
            self._new_skills = set()
            self._skills_touched = False
            self._new_category = None
            self._new_open = False
            self._place_view_parts()
            self._collapsed.discard(self._new_rarity)
            self._paint_new_task()

    def _rename_task(self, task: Task) -> None:
        title = simpledialog.askstring(
            "Rename task", "Task:", initialvalue=task.title, parent=self.root
        )
        if title is not None:
            self.call(self.book.rename_task, task.id, title)

    def _delete_task(self, task: Task) -> None:
        if messagebox.askyesno(
            "Delete task",
            f"Remove “{task.title}” from the catalogue?\n\nXP you've already earned from it is kept.",
            parent=self.root,
        ):
            self.call(self.book.delete_task, task.id)

    def _toggle_sound(self) -> None:
        self.sounds.enabled = not self.sounds.enabled
        self.call(self.book.set_setting, "sound", self.sounds.enabled)
        self._paint_sound()
        if self.sounds.enabled:
            self.sounds.play("complete")

    def _paint_sound(self) -> None:
        self._sound_chip.update_style(
            text="♪  Sound on" if self.sounds.enabled else "♪  Sound off",
            fg=self.palette.primary if self.sounds.enabled else self.palette.faint,
        )

    def _toggle_theme(self) -> None:
        day = self.journal.day if self.journal else self.book.today()
        if self.journal is not None:
            self.journal.flush()
        palette = LIGHT if self.palette is DARK else DARK
        self.theme = Theme(self.root, palette, self.fonts)
        self.call(self.book.set_setting, "theme", palette.name)
        self._build(day)
        if self._mini is not None:
            self._mini.rebuild()

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status bar for a few seconds."""
        self._status.configure(text=message, fg=self.palette.red if error else self.palette.muted)
        if self._status_job is not None:
            self.root.after_cancel(self._status_job)
        self._status_job = self.root.after(
            seconds * 1000, lambda: self._status.configure(text="")
        )
        if self._mini is not None:
            self._mini.say(message, error=error)

    def _on_wheel(self, event: tk.Event[Any]) -> None:
        try:
            target: tk.Misc | None = self.root.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            return
        while target is not None and not isinstance(target, ScrollList):
            target = target.master
        if target is not None:
            upward = event.num == 4 or getattr(event, "delta", 0) > 0
            target.scroll(-1 if upward else 1)

    def _tick(self) -> None:
        """Roll everything over at midnight."""
        today = self.book.today()
        if today != self._known_today:
            if self.journal is not None and self.journal.day == self._known_today:
                self.journal.show_day(today)
            self._known_today = today
            self._journal_tier_seen = self.book.journal_state().tier
            self.refresh_tasks(animate=False)
        self.root.after(30_000, self._tick)

    # ----- mini window -----

    def open_mini(self) -> None:
        """Swap the full window for the small always-on-top one."""
        if self.journal is not None:
            self.journal.flush()
        if self._mini is None:
            self._mini = MiniWindow(self)
        self.root.withdraw()
        self._mini.deiconify()
        self._mini.lift()

    def close_mini(self) -> None:
        """Close the small window and bring back the full one."""
        if self._mini is not None:
            self.call(self.book.set_setting, "mini.size", self._mini.size_text())
            self._mini.destroy()
            self._mini = None
        self.root.deiconify()
        self.root.lift()
        self.refresh_tasks(animate=False)

    def _quit(self) -> None:
        if self.journal is not None:
            self.journal.flush()
        if self.root.state() == "normal":
            self.call(self.book.set_setting, "window", self.root.geometry().split("+")[0])
        self.book.close()
        self.root.destroy()


# =============================================================================
# UI: mini window
# =============================================================================


class MiniWindow(tk.Toplevel):
    """A small window listing tasks not yet logged today, with a quick-add box."""

    def __init__(self, app: App) -> None:
        """Create the window for ``app`` and place it in its corner."""
        super().__init__(app.root)
        self._app = app
        self._book = app.book
        px = app.theme.px
        self.title(f"{APP_NAME} mini")
        self.minsize(px(270), px(300))
        self.geometry(self._book.setting("mini.size", f"{px(330)}x{px(560)}"))
        self.protocol("WM_DELETE_WINDOW", app.close_mini)
        self._on_top = bool(self._book.setting("mini.on_top", True))
        self._corner = Corner(self._book.setting("mini.corner", Corner.TOP_RIGHT.value))
        self.attributes("-topmost", self._on_top)
        self._margin = px(12)
        self._status_job: str | None = None
        self._build()
        self.after(50, self._place_in_corner)

    @property
    def _theme(self) -> Theme:
        return self._app.theme

    def size_text(self) -> str:
        """Return the window's current size as ``WIDTHxHEIGHT``."""
        return f"{self.winfo_width()}x{self.winfo_height()}"

    def rebuild(self) -> None:
        """Redraw after a theme change."""
        self._build()

    def _build(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        theme = self._theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.configure(bg=palette.bg)

        top = tk.Frame(self, bg=palette.bg)
        top.pack(fill="x", padx=px(14), pady=(px(14), px(6)))
        heading = tk.Frame(top, bg=palette.bg)
        heading.pack(side="left")
        tk.Label(heading, text="Tasks", font=fonts.heading, bg=palette.bg, fg=palette.text).pack(
            anchor="w"
        )
        self._level_label = tk.Label(heading, font=fonts.small, bg=palette.bg, fg=palette.muted)
        self._level_label.pack(anchor="w")
        self._bar = ProgressBar(heading, theme, bg=palette.bg, width=150, height=5)
        self._bar.pack(anchor="w", pady=(px(3), 0))
        Chip(
            top, theme, "Full view", bg=palette.bg, fill=palette.primary, fg=palette.on_primary,
            hover_fill=palette.primary_hover, font=fonts.small_bold,
            command=self._app.close_mini, padx=12, pady=6, radius=10,
        ).pack(side="right", anchor="n")  # fmt: skip

        controls = tk.Frame(self, bg=palette.bg)
        controls.pack(fill="x", padx=px(14))
        self._top_chip = Chip(
            controls, theme, "", bg=palette.bg, fill=palette.bg, fg=palette.muted,
            font=fonts.small_bold, command=self._toggle_on_top, padx=10, pady=4,
        )  # fmt: skip
        self._top_chip.pack(side="left")
        self._corner_chip = Chip(
            controls, theme, "", bg=palette.bg, fill=palette.bg, fg=palette.muted,
            outline=palette.border, hover_fill=palette.surface, font=fonts.small_bold,
            command=self._cycle_corner, padx=10, pady=4,
        )  # fmt: skip
        self._corner_chip.pack(side="left", padx=(px(6), 0))
        self._paint_controls()

        self._quick_add = Field(self, theme, "Quick add to My tasks", bg=palette.bg)
        self._quick_add.pack(side="bottom", fill="x", padx=px(14), pady=(px(4), px(14)))
        self._quick_add.on_return(self._add)
        self._status = tk.Label(
            self, text="", font=fonts.small, bg=palette.bg, fg=palette.muted, anchor="w"
        )
        self._status.pack(side="bottom", fill="x", padx=px(16))

        card = Panel(
            self, theme, bg=palette.bg, fill=palette.surface, outline=palette.border,
            radius=16, padx=10, pady=8, shadow=True,
        )  # fmt: skip
        card.pack(fill="both", expand=True, padx=px(14), pady=(px(10), px(4)))
        self._list = ScrollList(card.inner, palette.surface)
        self._list.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the current data."""
        theme = self._theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        character = self._book.character()
        streak = self._book.records().current_streak
        self._level_label.configure(
            text=f"Level {character.level} {character_title(character.level)}"
            + (f"  ·  ▲ {streak}-day streak" if streak else "")
        )
        self._bar.set(character.fraction)
        self._list.clear()

        journal = self._book.journal_state()
        line = (
            f"Journal: {journal.bullets} bullets · {journal.tier.label}"
            if journal.tier else "Journal: nothing written yet today"
        )  # fmt: skip
        tk.Label(
            self._list.inner, text=line, font=fonts.small_bold, bg=palette.surface,
            fg=rarity_colour(journal.tier, palette) if journal.tier else palette.faint, anchor="w",
        ).pack(fill="x", padx=px(6), pady=(px(6), 0))  # fmt: skip

        for rarity, states in self._book.task_states(scope=SCOPE_MINE).items():
            left = [state for state in states if not state.done_today]
            if not left:
                continue
            tk.Label(
                self._list.inner, text=f"◆  {rarity.label.upper()}", font=fonts.tiny_bold,
                bg=palette.surface, fg=rarity_colour(rarity, palette), anchor="w",
            ).pack(fill="x", padx=px(6), pady=(px(10), px(2)))  # fmt: skip
            for state in left:
                self._row(state)

    def say(self, message: str, *, error: bool = False) -> None:
        """Show a short message under the list."""
        palette = self._theme.palette
        self._status.configure(text=message, fg=palette.red if error else palette.muted)
        if self._status_job is not None:
            self.after_cancel(self._status_job)
        self._status_job = self.after(6000, lambda: self._status.configure(text=""))

    def _row(self, state: TaskState) -> None:
        theme = self._theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        task = state.task
        colour = rarity_colour(task.rarity, palette)
        tile = Panel(
            self._list.inner, theme, bg=palette.surface, fill=palette.surface,
            radius=10, padx=6, pady=5, fit="y",
        )  # fmt: skip
        tile.pack(fill="x")
        Orb(
            tile.inner, theme, bg=palette.surface, size=20, colour=colour,
            command=lambda orb: self._app.log_task(task, orb),
        ).pack(side="left", anchor="n", pady=px(1))  # fmt: skip
        column = tk.Frame(tile.inner, bg=palette.surface)
        column.pack(side="left", fill="x", expand=True, padx=(px(10), 0))
        label = tk.Label(
            column,
            text=task.title,
            font=fonts.body,
            bg=palette.surface,
            fg=palette.text if task.rarity is Rarity.COMMON else colour,
            anchor="w",
            justify="left",
        )
        label.pack(fill="x")
        wrap_to_width(label)
        tags = "  ".join(skill.short for skill in task.skills)
        extra = f"   ▲ {state.streak}" if state.streak >= 2 else ""
        tk.Label(
            column, text=f"{tags}  +{state.reward}{extra}", font=fonts.tiny_bold,
            bg=palette.surface, fg=palette.muted, anchor="w",
        ).pack(fill="x")  # fmt: skip
        on_hover(tile, lambda: tile.set_fill(palette.hover), lambda: tile.set_fill(palette.surface))

    def _add(self) -> None:
        text = self._quick_add.value()
        skills = suggest_skills(text) or (Skill.WISDOM,)
        if self._app.call(self._book.add_task, text, Rarity.COMMON, skills) is not None:
            self._quick_add.entry.delete(0, "end")

    def _paint_controls(self) -> None:
        palette = self._theme.palette
        if self._on_top:
            self._top_chip.update_style(
                text="✓  Pinned on top", fill=palette.primary_soft, fg=palette.primary,
                outline=None, hover_fill=mix(palette.primary_soft, palette.primary, 0.12),
            )  # fmt: skip
        else:
            self._top_chip.update_style(
                text="Pin on top", fill=palette.bg, fg=palette.muted,
                outline=palette.border, hover_fill=palette.surface,
            )  # fmt: skip
        self._corner_chip.update_style(text=f"Position: {self._corner.label}")

    def _toggle_on_top(self) -> None:
        self._on_top = not self._on_top
        self.attributes("-topmost", self._on_top)
        self._app.call(self._book.set_setting, "mini.on_top", self._on_top)
        self._paint_controls()

    def _cycle_corner(self) -> None:
        self._corner = self._corner.next()
        self._app.call(self._book.set_setting, "mini.corner", self._corner.value)
        self._paint_controls()
        self._place_in_corner()

    def _place_in_corner(self) -> None:
        if self._corner is Corner.FREE:
            return
        self.update_idletasks()
        left, top, right, bottom = screen_work_area(self)
        border = max(self.winfo_rootx() - self.winfo_x(), 0)
        title_bar = max(self.winfo_rooty() - self.winfo_y(), 0)
        outer_width = self.winfo_width() + 2 * border
        outer_height = self.winfo_height() + title_bar + border
        x = left + self._margin
        y = top + self._margin
        if self._corner in (Corner.TOP_RIGHT, Corner.BOTTOM_RIGHT):
            x = right - outer_width - self._margin
        if self._corner in (Corner.BOTTOM_LEFT, Corner.BOTTOM_RIGHT):
            y = bottom - outer_height - self._margin
        self.geometry(f"+{max(x, left)}+{max(y, top)}")


# =============================================================================
# Start-up
# =============================================================================


def enable_sharp_text() -> None:
    """Ask Windows not to blur the window on high-resolution screens."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()


def main() -> None:
    """Open Daybook."""
    enable_sharp_text()
    try:
        database = Database(default_data_dir() / DATABASE_NAME)
    except (DaybookError, OSError, sqlite3.Error) as error:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, f"Daybook couldn't open its database.\n\n{error}")
        return
    book = Daybook(database)
    root = tk.Tk()
    App(root, book)
    root.mainloop()


if __name__ == "__main__":
    main()
