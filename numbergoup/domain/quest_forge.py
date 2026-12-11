"""The Quest Forge: a goal and a few answers made into a quest's plan, offline.

Five questions: the goal, what kind of goal it is, the day it's for (if any),
how far along it is, and the hours a week there are for it. The kind picks a
template of stages and steps (:data:`TEMPLATES`, written for any goal of its
kind); how far along drops the stages already behind; and the stages get days
to reach them by, spread evenly to the day it's for or, without one, paced by
the hours a week. Each stage ends in a checkpoint. What comes out is a plan to
change as you like: nothing is sent anywhere to make it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import MAX_QUEST_TITLE, clean_quest_title
from numbergoup.domain.quest_file import QuestPlan, StagePlan, StepPlan
from numbergoup.domain.quest_stages import StageSetting

LEAST_STAGES = 2
"""However far along, the plan keeps at least this many stages."""
LONGEST = timedelta(days=5 * 365)
"""The furthest day a goal can be for."""


class Kind(Enum):
    """What kind of goal it is: (its name to people, a line on what it covers)."""

    LAUNCH = ("Launch something", "a business, a product, an event, a side project")
    LEARN = ("Learn a skill", "a language, an instrument, a trade, a course")
    FITNESS = ("Get fitter", "a race, a strength goal, a sport, a healthier routine")
    MONEY = ("Save or pay off", "a fund, a deposit, a debt, a big purchase")
    CHANGE = ("Make a big change", "a move, a new job, a new routine")
    CREATE = ("Make something", "writing, art, music, a build, a renovation")

    def __init__(self, label: str, covers: str) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.covers = covers


class Start(Enum):
    """How far along the goal is already: (its name, how many opening stages it skips)."""

    FRESH = ("Just starting", 0)
    GROUNDWORK = ("The groundwork's done", 1)
    UNDER_WAY = ("Well under way", 2)

    def __init__(self, label: str, skips: int) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.skips = skips


class Pace(Enum):
    """The hours a week there are for it: (its name, weeks a stage takes without a day)."""

    LIGHT = ("An hour or two a week", 4)
    STEADY = ("Three to five hours a week", 2)
    FULL = ("More than five hours a week", 1)

    def __init__(self, label: str, weeks: int) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.weeks = weeks


TEMPLATES: dict[Kind, tuple[tuple[str, tuple[str, ...]], ...]] = {
    Kind.LAUNCH: (
        (
            "Shape the idea",
            (
                "Write the goal in one sentence: who it's for and why",
                "Talk to five people it's for",
                "Look at three others doing something like it",
                "Decide what the first version includes, and what it doesn't",
            ),
        ),
        (
            "Set it up",
            (
                "Work out what it will cost, and where the money comes from",
                "Sort the paperwork: registration, permits, insurance",
                "Get the tools, place or supplies it needs",
                "Set up a way to track money in and out",
            ),
        ),
        (
            "Build the first version",
            (
                "Make the smallest version you could show someone",
                "Show it to three people and note what they say",
                "Fix the biggest problem they found",
                "Set the price or the terms",
            ),
        ),
        (
            "Launch",
            (
                "Pick the launch day and tell people",
                "Make one page or flyer that explains it",
                "Launch",
                "Ask the first people for feedback and a referral",
            ),
        ),
    ),
    Kind.LEARN: (
        (
            "Set up",
            (
                "Write down why you're learning it",
                "Choose one main course, book or teacher",
                "Set a regular time to practise",
                "Learn the very basics",
            ),
        ),
        (
            "Foundations",
            (
                "Practise the basics until they're easy",
                "Learn the most common words, chords, moves or tools",
                "Keep a log of each session",
                "Find someone a little ahead of you to ask",
            ),
        ),
        (
            "Practice",
            (
                "Take on a small real task with it",
                "Get feedback from someone who knows",
                "Work on your weakest part for a week",
                "Do it in front of someone",
            ),
        ),
        (
            "Use it",
            (
                "Set a small test or project to show it",
                "Do the test or finish the project",
                "Look back at where you started",
                "Decide what to learn next",
            ),
        ),
    ),
    Kind.FITNESS: (
        (
            "Get ready",
            (
                "Set the goal you'll measure: a time, a weight, a distance",
                "Check with a doctor if you have any health worries",
                "Get the gear you need",
                "Choose three set days a week",
            ),
        ),
        (
            "Build the habit",
            (
                "Do three short sessions a week for two weeks",
                "Record each session",
                "Sort out sleep and water",
            ),
        ),
        (
            "Build up",
            (
                "Add a little each week, never much",
                "Add one session of something different",
                "Take a rest week",
                "Test yourself against the goal",
            ),
        ),
        (
            "Peak",
            (
                "Do your hardest planned week",
                "Ease off before the day",
                "Do it: the race, the lift, the game",
                "Set the next goal",
            ),
        ),
    ),
    Kind.MONEY: (
        (
            "Know the numbers",
            (
                "Set the amount and the day it's for",
                "Work out how much a month that takes",
                "List what comes in and goes out each month",
            ),
        ),
        (
            "Set it up",
            (
                "Open a separate account for it, or set the extra payment",
                "Set up an automatic transfer on payday",
                "Add it as a goal in the Coffers",
            ),
        ),
        (
            "Find the money",
            (
                "Cancel one thing you don't use",
                "Pick one cost to cut for a month",
                "Put any windfall towards it",
                "Look for one way to earn a little more",
            ),
        ),
        (
            "Reach it",
            (
                "Reach a quarter of the way",
                "Reach half",
                "Reach three quarters",
                "Reach the goal",
            ),
        ),
    ),
    Kind.CHANGE: (
        (
            "Decide",
            (
                "Write down why you want the change",
                "List what it will cost: money, time, people",
                "Talk it over with someone you trust",
                "Set the day it happens by",
            ),
        ),
        (
            "Plan",
            (
                "List everything that has to happen, in order",
                "Find out what each step needs: forms, money, people",
                "Make a budget",
                "Tell the people it affects",
            ),
        ),
        (
            "Prepare",
            (
                "Do the paperwork",
                "Sort, sell or give away what won't come along",
                "Line up help for the day",
            ),
        ),
        (
            "Make the change",
            (
                "Do it",
                "Settle in: the first week",
                "Look back: what went well, what to change",
            ),
        ),
    ),
    Kind.CREATE: (
        (
            "Plan it",
            (
                "Write what it will be in one paragraph",
                "Collect ideas and examples you like",
                "Decide its size and the day to finish",
                "Get the tools and materials",
            ),
        ),
        (
            "First draft",
            (
                "Make a rough version of the whole thing",
                "Don't fix anything yet: just finish the draft",
                "Put it away for a few days",
            ),
        ),
        (
            "Make it good",
            (
                "Look at it fresh and list what to change",
                "Fix the biggest problems first",
                "Show it to someone and ask what they think",
                "Make the changes that matter",
            ),
        ),
        (
            "Finish and share",
            (
                "Do the final details",
                "Call it finished",
                "Share it, show it or use it",
            ),
        ),
    ),
}
"""Each kind's stages and their steps: general enough for any goal of its kind."""


@dataclass(frozen=True)
class Answers:
    """What the Quest Forge asks."""

    goal: str
    kind: Kind
    start: Start = Start.FRESH
    pace: Pace = Pace.STEADY
    by: date | None = None


def clean_goal(text: str) -> str:
    """Return the goal as a quest's title (``UserError`` if it's empty or too long)."""
    goal = " ".join(text.split())
    if not goal:
        raise UserError("Say what the goal is first.")
    if len(goal) > MAX_QUEST_TITLE:
        raise UserError(f"Keep the goal to {MAX_QUEST_TITLE} characters: it's the quest's name.")
    return clean_quest_title(goal)


def _days(count: int, answers: Answers, today: date) -> list[date]:
    if answers.by is None:
        return [today + timedelta(weeks=answers.pace.weeks * (n + 1)) for n in range(count)]
    if answers.by <= today:
        raise UserError("Pick a day after today for the goal.")
    if answers.by - today > LONGEST:
        raise UserError("Pick a day within five years.")
    span = (answers.by - today).days
    return [today + timedelta(days=round(span * (n + 1) / count)) for n in range(count)]


def forge(answers: Answers, today: date) -> QuestPlan:
    """Return the plan for ``answers``: the kind's stages, dated and each ending in a checkpoint.

    Raises:
        UserError: if the goal is empty or too long, or the day isn't after today.
    """
    title = clean_goal(answers.goal)
    stages = TEMPLATES[answers.kind]
    stages = stages[min(answers.start.skips, len(stages) - LEAST_STAGES) :]
    days = _days(len(stages), answers, today)
    plan = QuestPlan(title, f"{answers.kind.label}, made in the Quest Forge.")
    for (name, steps), day in zip(stages, days, strict=True):
        stage = StagePlan(name, setting=StageSetting(due=day))
        stage.steps = [StepPlan(step) for step in steps]
        stage.steps.append(StepPlan(f"{name}: look back, then go on", gate=True))
        plan.stages.append(stage)
    return plan
