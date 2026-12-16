"""Levels from XP, the character's title, records and what a change earned."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.categories import Category
from numbergoup.domain.milestones import Milestone
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.tasks import Task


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


def next_title(level: int) -> tuple[int, str] | None:
    """Return the next rank above ``level`` and the level it comes at, or None at the top."""
    above = [(minimum, title) for minimum, title in _TITLES if minimum > level]
    return min(above) if above else None


@dataclass(frozen=True)
class BrokenRecord:
    """A record just broken: its name and the new best."""

    name: str
    value: int
    unit: str = ""
    streak: bool = False
    """Whether it's a longest streak (which grows every day it goes on)."""

    @property
    def said(self) -> str:
        """Return it as announced: "Longest streak: 12 days"."""
        return f"{self.name}: {self.value:,}" + (f" {self.unit}" if self.unit else "")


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
    """The tasks' streaks in days, longest first: (task, longest, now)."""
    by_category: dict[Category, int] = field(default_factory=dict)
    today_xp: int = 0
    today_tasks: int = 0
    prior_best_xp: int = 0
    prior_best_tasks: int = 0
    journal_streak: int = 0
    """Days running with a journal bullet (today, or ending yesterday)."""
    journal_longest: int = 0
    journal_longest_end: date | None = None
    weekly_streaks: list[tuple[Task, int, int]] = field(default_factory=list)
    """The weekly duties' streaks in weeks, as :attr:`top_streaks`: (duty, longest, now)."""
    streaks_now: dict[int, int] = field(default_factory=dict)
    """Each live task's streak now, by its id: in weeks for a weekly duty, else in days."""
    today_journal: int = 0
    prior_best_journal: int = 0
    """The most journal bullets on a day before today."""

    def beaten_by(self, after: Records) -> list[BrokenRecord]:
        """Return the records ``after`` breaks that this snapshot hadn't yet.

        Each fires once: at the moment today first passes the best of earlier days.
        """
        beaten = []
        if self.longest_streak and after.longest_streak > self.longest_streak:
            beaten.append(
                BrokenRecord("Longest streak", after.longest_streak, "days", streak=True)
            )
        if after.prior_best_xp and self.today_xp <= after.prior_best_xp < after.today_xp:
            beaten.append(BrokenRecord("Most XP in a day", after.today_xp))
        if (
            after.prior_best_tasks
            and self.today_tasks <= after.prior_best_tasks < after.today_tasks
        ):
            beaten.append(BrokenRecord("Most tasks in a day", after.today_tasks))
        return beaten


@dataclass(frozen=True)
class Outcome:
    """What a change earned: XP, coin, a level-up and records."""

    xp: int
    coin: int
    bonus_percent: int
    character_level_up: int | None
    new_records: list[str]
    rarity: Rarity | None = None
    task: Task | None = None
    critical: bool = False
    """Whether the task was a critical, paying double coin."""
    first_today: bool = False
    """Whether it was the first task done today."""
    board_cleared: bool = False
    """Whether it finished every task on Daily tasks for today."""
    quest_milestone: str | None = None
    """What a ticked quest step finished: ``"quest"`` or ``"stage"`` (a milestone reached)."""
    milestone_name: str = ""
    """The milestone (or quest) a quest step finished, named in the celebration."""
    prize_box: str = ""
    """The game whose prize box finishing a quest earned (its label), if one was."""
    milestones: tuple[Milestone, ...] = ()
    """Streaks that reached a mark and totals that went past one (each with its fanfare)."""
    secrets: tuple[str, ...] = ()
    """The secrets found, each as said: "Banana Republic: You wrote banana 10 times."."""

    @property
    def celebrated(self) -> bool:
        """Return whether this deserves the big fanfare."""
        return bool(
            self.character_level_up
            or self.new_records
            or self.milestones
            or self.secrets
            or self.critical
            or self.board_cleared
            or self.quest_milestone in ("stage", "quest")
            or self.rarity in (Rarity.EPIC, Rarity.LEGENDARY)
        )
