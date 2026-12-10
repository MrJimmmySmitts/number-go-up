"""What the phone's screens show, as plain data (no toolkit), read from a :class:`Book`.

Done today lists the duties, daily tasks and challenges done today, each once.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from numbergoup.domain.categories import Category
from numbergoup.domain.progress import Progress, character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.tasks import TaskState
from numbergoup.domain.text import short_date
from numbergoup.games.coin import coin_for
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

    @property
    def coin(self) -> int:
        """Return the coin it pays each time it's done (by its rarity, as on the desktop)."""
        return coin_for(self.rarity)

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
    journal: list[str]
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
        task.category,
    )  # fmt: skip


def today_of(book: Book) -> Today:
    """Read the Today screen from ``book``: what's left to do first, then what's done."""
    today = book.today()
    character = book.progress.character()
    duties = [d for d in book.tasks.weekly_duties() if d.day == today]
    daily = book.tasks.daily()
    count, xp = book.tasks.today_summary()
    journal = book.journal.state()
    seen: set[int] = set()
    done: list[TodayTask] = []
    for duty in duties:
        if duty.done and duty.task.id not in seen:
            seen.add(duty.task.id)
            done.append(item_of(duty.state, True))
    for state in daily:
        if state.done_today and state.task.id not in seen:
            seen.add(state.task.id)
            done.append(item_of(state, True))
    for state in book.challenges.today():
        if state.done_today and state.task.id not in seen:
            seen.add(state.task.id)
            done.append(item_of(state, True))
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
        journal=[entry.text for entry in book.journal.entries_on(today)],
        journal_tier=journal.tier,
        duties=[item_of(d.state, False) for d in duties if not d.done],
        daily=[item_of(s, False) for s in daily if not s.done_today],
        done=done,
    )


def plural(count: int, word: str) -> str:
    """Return ``1 day`` or ``3 days``."""
    return f"{count:,} {word}" if count == 1 else f"{count:,} {word}s"


def records_of(book: Book) -> list[tuple[str, str]]:
    """Return the Records screen as (label, value) lines."""
    records = book.progress.records()

    def on(value: str, day: date | None) -> str:
        return f"{value}  ·  {short_date(day)}" if day is not None else value

    lines = [
        ("Current streak", plural(records.current_streak, "day")),
        ("Longest streak", on(plural(records.longest_streak, "day"), records.longest_streak_end)),
        ("Best day (XP)", on(f"{records.best_day_xp:,} XP", records.best_day_xp_date)),
        (
            "Best day (tasks)",
            on(plural(records.best_day_tasks, "task"), records.best_day_tasks_date),
        ),
        ("Best journal", on(plural(records.best_journal, "bullet"), records.best_journal_date)),
        ("Tasks logged", f"{records.total_logged:,}"),
    ]
    lines += [(rarity.label, f"{count:,}") for rarity, count in records.by_rarity.items() if count]
    lines += [
        (f"Streak: {task.title}", plural(streak, "day"))
        for task, streak, _best in records.top_streaks
    ]
    return lines
