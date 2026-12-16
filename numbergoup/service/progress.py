"""Progress: the character level, records, and what a change earned.

Every completion's XP is shared between its task's stats (see
:mod:`numbergoup.domain.skills`): each stat has its own level, and all of it together
with the Quest Board's steps and the one-off rewards makes the character level.

A record broken pays its one-off reward (:mod:`numbergoup.domain.rewards`) as the
change that broke it is described.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from numbergoup.domain.categories import Category
from numbergoup.domain.fanfare import (
    BULLETS,
    DAYS_ACTIVE,
    QUESTS_DONE,
    STEPS_DONE,
    TASKS_DONE,
    WORDS,
    Standing,
    broken,
    milestones,
)
from numbergoup.domain.progress import CHARACTER_XP_SCALE, Outcome, Progress, Records, progress_for
from numbergoup.domain.quest_records import QuestRecords, quest_records
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.rewards import record_reward
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import current_streak, longest_streak, week_streaks
from numbergoup.domain.tasks import Task, TaskKind
from numbergoup.domain.words import count_words
from numbergoup.games.coin import task_coin
from numbergoup.service.hub import Hub
from numbergoup.service.rewards import RewardService
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.ledger import LedgerStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.quest_board import QuestStore
from numbergoup.storage.tallies import TallyStore
from numbergoup.storage.tasks import TaskStore


@dataclass(frozen=True)
class Snapshot:
    """Coin earned from tasks, the character and everything celebrated, to compare later."""

    coin: int
    character: Progress
    standing: Standing


TOP_STREAKS = 6
"""How many tasks' streaks the records list (and as many weekly duties')."""


def _ranked(streaks: Iterable[tuple[Task, int, int]]) -> list[tuple[Task, int, int]]:
    """Return the streaks (task, longest, now) longest first, the top :data:`TOP_STREAKS`."""
    kept = (item for item in streaks if item[1] >= 1)
    return sorted(kept, key=lambda item: (-item[1], -item[2], item[0].title))[:TOP_STREAKS]


def _task_streaks(
    live: Iterable[Task], days: dict[int, set[date]], today: date
) -> tuple[list[tuple[Task, int, int]], list[tuple[Task, int, int]], dict[int, int]]:
    """Return the live tasks' streaks in days, and the weekly duties' in weeks, ranked.

    Then each one's streak now, by its id (a monthly or yearly task's in days too).
    """
    daily, weekly, now = [], [], {}
    for task in live:
        logged = days.get(task.id)
        if not logged:
            continue
        if task.is_duty:
            weeks_now, longest_weeks = week_streaks(logged, today)
            weekly.append((task, longest_weeks, weeks_now))
            now[task.id] = weeks_now
            continue
        now[task.id] = current_streak(logged, today)
        if not task.is_scheduled:
            daily.append((task, longest_streak(logged)[0], now[task.id]))
    return _ranked(daily), _ranked(weekly), now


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
        self._tallies = TallyStore(hub.database)
        self.rewards = RewardService(hub)
        """The one-off rewards for records and secrets."""

    def character(self) -> Progress:
        """Return the overall character level, from all XP earned (tasks, quests, rewards)."""
        quests = sum(state.xp for state in self._quests.states())
        rewards = self.rewards.totals()[0]
        tasks = sum(self._log_store.skill_xp().values())
        return progress_for(tasks + quests + rewards, CHARACTER_XP_SCALE)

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

        top, weekly, now = _task_streaks(self._task_store.tasks(), days, today)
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
            streaks_now=now,
            today_journal=counts.get(today, 0),
            prior_best_journal=max((n for day, n in counts.items() if day < today), default=0),
        )

    def quest_records(self) -> QuestRecords:
        """Work out the Quest Board's records: quests, milestones, steps and its streak."""
        return quest_records(self._quests.states(), self._hub.today())

    def snapshot(self, *, words: bool = False) -> Snapshot:
        """Return progress and records now, to pass to :meth:`outcome` after a change.

        With ``words``, the words written are counted too (they take longer: only a change
        to the writing asks for them).
        """
        coin = task_coin(self._ledger.tasks_done()) + self.rewards.totals()[1]
        return Snapshot(coin, self.character(), self.standing(words=words))

    def standing(self, *, words: bool = False) -> Standing:
        """Return everything a change is celebrated for: records, the Quest Board's, totals."""
        records, quests = self.records(), self.quest_records()
        counts = self._tallies.counts()
        totals = {
            TASKS_DONE: records.total_logged,
            STEPS_DONE: quests.steps_done,
            QUESTS_DONE: quests.finished,
            BULLETS: counts["journal"],
            DAYS_ACTIVE: counts["days"],
        }
        if words:
            totals[WORDS] = count_words(text for _day, text in self._tallies.writing())
        return Standing(records, quests, totals)

    def outcome(
        self,
        before: Snapshot,
        xp: int,
        bonus: int,
        rarity: Rarity | None,
        task: Task | None,
    ) -> Outcome:
        """Describe what a change earned, compared with ``before``.

        Its milestones are the streaks and totals that reached a mark (the task's own
        streak too, if it's given), and its records those broken: each pays its one-off
        reward, counted in the XP and coin.
        """
        words = WORDS in before.standing.totals
        standing = self.standing(words=words)
        records = broken(before.standing, standing)
        today = self._hub.today()
        found = (record_reward(r.name, r.value, today, streak=r.streak) for r in records)
        bonus_xp, _coin = self.rewards.pay(reward for reward in found if reward is not None)
        after = self.snapshot(words=words)
        level = after.character.level
        return Outcome(
            xp=xp + bonus_xp,
            coin=after.coin - before.coin,
            bonus_percent=bonus,
            character_level_up=level if level > before.character.level else None,
            new_records=[record.said for record in records],
            rarity=rarity,
            task=task,
            milestones=tuple(milestones(before.standing, standing, task)),
        )
