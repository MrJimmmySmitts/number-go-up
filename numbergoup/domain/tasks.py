"""Tasks, and how one stands today."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum

from numbergoup.domain.categories import Category
from numbergoup.domain.dated import describe_dated, is_dated
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY, describe_schedule
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import with_bonus


class TaskKind(str, Enum):
    """Whether a task is ticked off by hand or tracked automatically."""

    NORMAL = "normal"
    JOURNAL = "journal"


@dataclass
class Task:
    """Something worth doing, which pays XP and coin by its rarity when logged.

    ``skills`` are the stats it trains (:mod:`numbergoup.domain.skills`). It repeats
    on ``weekdays`` (bits, :mod:`~numbergoup.domain.schedule`), or monthly on
    ``month_day``, or yearly on ``month_day`` of ``month``
    (:mod:`~numbergoup.domain.dated`): one of these at a time, the dates winning.
    """

    id: int
    title: str
    rarity: Rarity
    skills: tuple[Skill, ...]
    kind: TaskKind = TaskKind.NORMAL
    category: Category = Category.OTHER
    starred: bool = False
    weekdays: int = 0
    month_day: int = 0
    month: int = 0
    due_from: date | None = None
    """The day a monthly or yearly schedule was set: its dates before then aren't due."""

    @property
    def is_duty(self) -> bool:
        """Return whether the task is a weekly duty (scheduled on some days, not all)."""
        return 0 < self.weekdays < EVERY_DAY and not self.is_dated

    @property
    def is_dated(self) -> bool:
        """Return whether the task is due monthly or yearly, on a date."""
        return is_dated(self.month_day, self.month)

    @property
    def is_monthly(self) -> bool:
        """Return whether the task is due once a month."""
        return self.is_dated and not self.month

    @property
    def is_yearly(self) -> bool:
        """Return whether the task is due once a year."""
        return self.is_dated and bool(self.month)

    @property
    def is_scheduled(self) -> bool:
        """Return whether the task is due on set days: weekly, monthly or yearly."""
        return self.is_duty or self.is_dated

    @property
    def schedule(self) -> str:
        """Describe when it's due: ``Every day``, ``Mon & Thu``, ``Monthly on the 1st``..."""
        if self.is_dated:
            return describe_dated(self.month_day, self.month)
        return describe_schedule(self.weekdays)

    @property
    def is_every_day(self) -> bool:
        """Return whether the task is scheduled for every day."""
        return self.weekdays == EVERY_DAY and not self.is_dated


@dataclass(frozen=True)
class TaskState:
    """A task as it stands today."""

    task: Task
    done_today: bool
    streak: int
    best_streak: int
    times_logged: int
    bonus_percent: int
    recent_count: int = 0

    @property
    def reward(self) -> int:
        """Return the XP for logging it today (or got, if done)."""
        return with_bonus(self.task.rarity.xp, self.bonus_percent)


@dataclass(frozen=True)
class DutyState:
    """One duty on one of its days: weekly, monthly or yearly."""

    state: TaskState
    day: date
    done: bool

    @property
    def task(self) -> Task:
        """Return the duty's task."""
        return self.state.task
