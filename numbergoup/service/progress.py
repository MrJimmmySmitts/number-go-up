"""Progress: the character level, records, and what a change earned.

Every completion's XP is shared between its task's stats (see
:mod:`numbergoup.domain.skills`): each stat has its own level, and all of it together
with the Quest Board's steps makes the character level.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from numbergoup.domain.categories import Category
from numbergoup.domain.progress import CHARACTER_XP_SCALE, Outcome, Progress, Records, progress_for
from numbergoup.domain.quest_records import QuestRecords, quest_records
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import current_streak, longest_streak, week_streaks
from numbergoup.domain.tasks import Task, TaskKind
from numbergoup.games.coin import task_coin
from numbergoup.service.hub import Hub
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.ledger import LedgerStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.quest_board import QuestStore
from numbergoup.storage.tasks import TaskStore

Snapshot = tuple[int, Progress, Records]
"""Coin earned from tasks, character progress and records at one moment, to compare later."""


TOP_STREAKS = 6
"""How many tasks' streaks the records list (and as many weekly duties')."""


def _ranked(streaks: Iterable[tuple[Task, int, int]]) -> list[tuple[Task, int, int]]:
    """Return the streaks (task, longest, now) longest first, the top :data:`TOP_STREAKS`."""
    kept = (item for item in streaks if item[1] >= 1)
    return sorted(kept, key=lambda item: (-item[1], -item[2], item[0].title))[:TOP_STREAKS]


def _task_streaks(
    live: Iterable[Task], days: dict[int, set[date]], today: date
) -> tuple[list[tuple[Task, int, int]], list[tuple[Task, int, int]]]:
    """Return the live tasks' streaks in days, and the weekly duties' in weeks, ranked."""
    daily, weekly = [], []
    for task in live:
        logged = days.get(task.id)
        if not logged:
            continue
        if task.is_duty:
            weeks_now, longest_weeks = week_streaks(logged, today)
            weekly.append((task, longest_weeks, weeks_now))
        elif not task.is_scheduled:
            daily.append((task, longest_streak(logged)[0], current_streak(logged, today)))
    return _ranked(daily), _ranked(weekly)


class ProgressService:
    """Works out levels and records from the XP and logs earned so far."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s database."""
        self._hub = hub
        self._journal_store = JournalStore(hub.database)
        self._task_store = TaskStore(hub.database)
        self._log_store = LogStore(hub.database)
        self._ledger = LedgerStore(hub.database)
        self._quests = QuestStore(hub.database)

    def character(self) -> Progress:
        """Return the overall character level, from all XP earned (tasks and quests)."""
        quests = sum(state.xp for state in self._quests.states())
        return progress_for(sum(self._log_store.skill_xp().values()) + quests, CHARACTER_XP_SCALE)

    def stats(self) -> dict[Skill, Progress]:
        """Return each stat's level, from the XP tasks have earned in it."""
        return {skill: progress_for(xp) for skill, xp in self._log_store.skill_xp().items()}

    def records(self) -> Records:
        """Work out streaks, personal bests and totals."""
        today = self._hub.today()
        days = self._log_store.log_days()
        tasks = self._task_store.all_tasks()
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
        xp_days = self._log_store.xp_by_day()
        best_xp_day = max(xp_days, key=lambda day: (xp_days[day], day), default=None)
        best_task_day = max(per_day, key=lambda day: (per_day[day], day), default=None)
        counts = self._journal_store.journal_counts()
        best_journal_day = max(counts, key=lambda day: (counts[day], day), default=None)

        top, weekly = _task_streaks(self._task_store.tasks(), days, today)
        written = {day for day, count in counts.items() if count}
        journal_longest, journal_end = longest_streak(written)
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
            top_streaks=top,
            by_category=by_category,
            today_xp=xp_days.get(today, 0),
            today_tasks=per_day.get(today, 0),
            prior_best_xp=max((xp for day, xp in xp_days.items() if day < today), default=0),
            prior_best_tasks=max((n for day, n in per_day.items() if day < today), default=0),
            journal_streak=current_streak(written, today),
            journal_longest=journal_longest,
            journal_longest_end=journal_end,
            weekly_streaks=weekly,
        )

    def quest_records(self) -> QuestRecords:
        """Work out the Quest Board's records: quests, milestones, steps and its streak."""
        return quest_records(self._quests.states(), self._hub.today())

    def snapshot(self) -> Snapshot:
        """Return progress and records now, to pass to :meth:`outcome` after a change."""
        return task_coin(self._ledger.tasks_done()), self.character(), self.records()

    def outcome(
        self,
        before: Snapshot,
        xp: int,
        bonus: int,
        rarity: Rarity | None,
        task: Task | None,
    ) -> Outcome:
        """Describe what a change earned, compared with ``before``."""
        coin_before, character_before, records_before = before
        coin_after, character_after, records_after = self.snapshot()
        return Outcome(
            xp=xp,
            coin=coin_after - coin_before,
            bonus_percent=bonus,
            character_level_up=(
                character_after.level if character_after.level > character_before.level else None
            ),
            new_records=records_before.beaten_by(records_after),
            rarity=rarity,
            task=task,
        )
