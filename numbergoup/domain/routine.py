"""The routine survey: the questions that help someone recall their routine.

A new profile starts with the survey (it can be skipped), and it can be run again
any time, whole or one question at a time. Each answer becomes a task directly.
The question it answers decides how that task is scheduled, and how rare a typed
answer is: things you do every day are Common and due daily, things you find
challenging are Rare, and so on.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import WEEKDAY_NAMES


class Plan(Enum):
    """How a question's answers are scheduled."""

    EVERY_DAY = "every_day"
    """Due every day: shown first in Daily tasks."""
    WEEKLY = "weekly"
    """A weekly duty, on a day picked for each answer."""
    NOW_AND_THEN = "now_and_then"
    """Not scheduled: found by searching, and dealt as Challenges."""


@dataclass(frozen=True)
class Question:
    """One question of the routine survey."""

    key: str
    """Its name in the default task list (``data/catalogue.txt``) and in the code."""
    label: str
    """A short name, for menus."""
    prompt: str
    """The question itself."""
    hint: str
    """Help with answering it."""
    example: str
    """An example answer, shown in the empty answer box."""
    plan: Plan
    rarity: Rarity
    """The rarity of an answer typed in (a suggested task keeps its own)."""
    pinned: bool
    """Whether its answers are pinned to Daily tasks."""


EVERY_DAY = Question(
    key="every_day",
    label="Things I do every day",
    prompt="What are the tasks that you do every day?",
    hint=(
        "Picture a normal day, from getting up to going to bed: meals, chores, getting ready,"
        " looking after someone. Small things count. Don't worry about remembering"
        " everything: you can add tasks any time."
    ),
    example="e.g. Make the bed",
    plan=Plan.EVERY_DAY,
    rarity=Rarity.COMMON,
    pinned=True,
)
WOULD_LIKE = Question(
    key="would_like",
    label="Things I'd like to do every day",
    prompt="What are some tasks that you would like to do every day?",
    hint=(
        "Habits you'd like to build, or used to have: moving more, reading, a moment of"
        " calm. They're worth a little more XP while you get into the swing of them."
    ),
    example="e.g. Read for 20 minutes",
    plan=Plan.EVERY_DAY,
    rarity=Rarity.UNCOMMON,
    pinned=True,
)
WEEKLY = Question(
    key="weekly",
    label="Things I get done every week",
    prompt="What things do you like to get done every week?",
    hint=(
        "The jobs that come round once a week: laundry, the food shop, bins night, a"
        " weekly call. Pick the day each one is usually done; it shows in Weekly duties."
    ),
    example="e.g. Do the laundry",
    plan=Plan.WEEKLY,
    rarity=Rarity.UNCOMMON,
    pinned=False,
)
NOW_AND_THEN = Question(
    key="occasional",
    label="Things I do now and then",
    prompt="What are things you like to do occasionally?",
    hint=(
        "Appointments, bigger chores, catching up with people, days out. They're not"
        " scheduled: search for them when you do them, and they turn up as Challenges."
    ),
    example="e.g. Clean out the fridge",
    plan=Plan.NOW_AND_THEN,
    rarity=Rarity.UNCOMMON,
    pinned=False,
)
CHALLENGING = Question(
    key="challenging",
    label="Things I find challenging",
    prompt="What things do you find challenging to do?",
    hint=(
        "The things that are hard to start or keep putting off. They're Rare, so they're"
        " worth more XP, and they're pinned to Daily tasks as a gentle nudge."
    ),
    example="e.g. Make that phone call",
    plan=Plan.NOW_AND_THEN,
    rarity=Rarity.RARE,
    pinned=True,
)

QUESTIONS = (EVERY_DAY, WOULD_LIKE, WEEKLY, NOW_AND_THEN, CHALLENGING)
"""The survey's questions, in the order they're asked."""

DEFAULT_WEEKDAY = 1 << WEEKDAY_NAMES.index("Sat")
"""The day a weekly answer is due if no day was picked for it."""


def question(key: str) -> Question:
    """Return the question called ``key`` (``ValueError`` if there's none)."""
    for each in QUESTIONS:
        if each.key == key:
            return each
    raise ValueError(f"no routine question called {key!r}")
