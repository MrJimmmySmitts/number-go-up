"""Tasks, and how one stands today."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum

from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import with_bonus


class TaskKind(str, Enum):
    """Whether a task is ticked off by hand or tracked automatically."""

    NORMAL = "normal"
    JOURNAL = "journal"


@dataclass
class Task:
    """Something worth doing, which pays XP and coin by its rarity when logged.

    ``skills`` are its legacy stats (:mod:`numbergoup.domain.skills`), kept but unused.
    """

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
    recent_count: int = 0

    @property
    def reward(self) -> int:
        """Return the XP for logging it today (or got, if done)."""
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
