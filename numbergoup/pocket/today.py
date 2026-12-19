"""What the phone's screens show, as plain data (no toolkit), read from a :class:`Book`.

Done today lists the duties, daily tasks and challenges done today, each once.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from numbergoup.domain.categories import Category
from numbergoup.domain.progress import Progress, character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.tasks import DutyState, TaskState
from numbergoup.games.coin import coin_for, with_streak
from numbergoup.service.book import Book


@dataclass(frozen=True)
class TodayTask:
    """One task on the Today screen."""

    task_id: int
    title: str
    rarity: Rarity
    reward: int
    streak: int
    done: bool
    skills: tuple[Skill, ...] = ()
    """The stats it trains, drawn as emblems."""
    category: Category = Category.OTHER
    bonus_percent: int = 0
    """Its streak's bonus to XP and coin today."""

    @property
    def coin(self) -> int:
        """Return the coin it pays today: by its rarity and streak, as on the desktop."""
        return with_streak(coin_for(self.rarity), self.bonus_percent)

    @property
    def hold_ms(self) -> int:
        """Return how long to hold it to complete it."""
        return self.rarity.hold_ms


@dataclass(frozen=True)
class Today:
    """The Today screen: the character, the journal, and today's tasks."""

    level: int
    title: str
    fraction: float
    into: int
    needed: int
    streak: int
    done_count: int
    xp_today: int
    journal: list[tuple[int, str]]
    """Today's journal bullets, each (level, text)."""
    journal_tier: Rarity | None
    duties: list[TodayTask]
    daily: list[TodayTask]
    done: list[TodayTask]
    stats: dict[Skill, Progress] | None = None
    """Each stat's level (none: not shown)."""


def item_of(state: TaskState, done: bool) -> TodayTask:
    """Return ``state`` as a task on the phone's screens."""
    task = state.task
    return TodayTask(
        task.id, task.title, task.rarity, state.reward, state.streak, done, task.skills,
        task.category, state.bonus_percent,
    )  # fmt: skip


def done_items(
    duties: Iterable[DutyState], daily: Iterable[TaskState], challenges: Iterable[TaskState]
) -> list[TodayTask]:
    """Return what's done today among ``duties``, ``daily`` and ``challenges``, each once.

    Duties come first, then daily tasks, then challenges, as on every Done today list
    (the phone's, the mini window's and the Bounty Board's), so they all agree.
    """
    seen: set[int] = set()
    done: list[TodayTask] = []
    finished = [duty.state for duty in duties if duty.done]
    finished += [state for state in (*daily, *challenges) if state.done_today]
    for state in finished:
        if state.task.id not in seen:
            seen.add(state.task.id)
            done.append(item_of(state, True))
    return done


def today_of(book: Book) -> Today:
    """Read the Today screen from ``book``: what's left to do first, then what's done."""
    today = book.today()
    character = book.progress.character()
    duties = book.tasks.due_today()
    daily = book.tasks.daily()
    count, xp = book.tasks.today_summary()
    journal = book.journal.state()
    done = done_items(duties, daily, book.challenges.today())
    return Today(
        level=character.level,
        title=character_title(character.level),
        stats=book.progress.stats(),
        fraction=character.fraction,
        into=character.into,
        needed=character.needed,
        streak=book.progress.records().current_streak,
        done_count=count,
        xp_today=xp,
        journal=[(entry.level, entry.text) for entry in book.journal.entries_on(today)],
        journal_tier=journal.tier,
        duties=[item_of(d.state, False) for d in duties if not d.done],
        daily=[item_of(s, False) for s in daily if not s.done_today],
        done=done,
    )
