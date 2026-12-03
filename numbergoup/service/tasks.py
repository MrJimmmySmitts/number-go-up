"""The task catalogue: browsing it, logging tasks done, and editing tasks."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from numbergoup.catalogue import CATALOGUE, REGULAR_MINIMUM, REGULAR_WINDOW_DAYS, guess_category
from numbergoup.domain.categories import Category
from numbergoup.domain.completions import Completion
from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY, weekday_bit
from numbergoup.domain.skills import DEFAULT_SKILL, Skill, ordered_skills, suggest_skills
from numbergoup.domain.streaks import (
    current_streak,
    longest_streak,
    run_ending,
    streak_bonus,
    with_bonus,
)
from numbergoup.domain.tasks import DutyState, Task, TaskKind, TaskState
from numbergoup.domain.text import clean_text
from numbergoup.service.hub import TOPIC_TASKS, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.tasks import TaskStore


class TaskService:
    """Finds, logs and edits tasks in the catalogue."""

    def __init__(self, hub: Hub, progress: ProgressService) -> None:
        """Work with ``hub``; ``progress`` reports what logging a task earned."""
        self._hub = hub
        self._progress = progress
        self._task_store = TaskStore(hub.database)
        self._log_store = LogStore(hub.database)
        self._journal_store = JournalStore(hub.database)

    # ----- browsing -----

    def states(self) -> list[TaskState]:
        """Return every catalogue task as it stands today."""
        today = self._hub.today()
        days = self._log_store.log_days()
        states = []
        for task in self._task_store.tasks():
            if task.kind is TaskKind.JOURNAL:
                continue
            logged = days.get(task.id, set())
            states.append(
                TaskState(
                    task=task,
                    done_today=today in logged,
                    streak=current_streak(logged, today),
                    best_streak=longest_streak(logged)[0],
                    times_logged=len(logged),
                    bonus_percent=streak_bonus(run_ending(logged, today - timedelta(days=1))),
                    last_logged=max(logged, default=None),
                    recent_count=sum(
                        1
                        for day in logged
                        if today - timedelta(days=REGULAR_WINDOW_DAYS) <= day < today
                    ),
                )
            )
        return states

    @staticmethod
    def _matches(
        state: TaskState, words: list[str], category: Category | None, rarity: Rarity | None
    ) -> bool:
        task = state.task
        if category is not None and task.category is not category:
            return False
        if rarity is not None and task.rarity is not rarity:
            return False
        if not words:
            return True
        haystack = " ".join(
            [task.title, task.category.label, task.rarity.value]
            + [f"{skill.label} {skill.short}" for skill in task.skills]
        ).casefold()
        return all(word in haystack for word in words)

    def find(
        self, query: str = "", category: Category | None = None, rarity: Rarity | None = None
    ) -> list[TaskState]:
        """Search the whole catalogue.

        Args:
            query: Words that must all appear in the title, category, rarity or skills.
            category: Only tasks in this category, if given.
            rarity: Only tasks of this rarity, if given.

        Returns:
            Matches, most-used first, then by rarity and title.
        """
        words = query.casefold().split()
        found = [state for state in self.states() if self._matches(state, words, category, rarity)]
        found.sort(
            key=lambda state: (
                -state.recent_count,
                not state.task.starred,
                state.task.rarity.rank,
                state.task.title.casefold(),
            )
        )
        return found

    def daily(
        self, query: str = "", category: Category | None = None, rarity: Rarity | None = None
    ) -> list[TaskState]:
        """Return your everyday tasks: scheduled every day, most-logged lately, then pinned.

        Weekly duties are left out (they have their own section). Topped up from
        the built-in starter set when there are fewer than eight. A search looks
        through the whole catalogue instead.
        """
        if query.strip():
            return self.find(query, category, rarity)
        states = [
            state
            for state in self.states()
            if not state.task.is_duty and self._matches(state, [], category, rarity)
        ]
        daily = [
            state
            for state in states
            if state.task.is_every_day or state.recent_count or state.task.starred
        ]
        daily.sort(
            key=lambda state: (
                not state.task.is_every_day,
                -state.recent_count,
                not state.task.starred,
                state.task.rarity.rank,
                state.task.title.casefold(),
            )
        )
        if len(daily) < REGULAR_MINIMUM:
            chosen = {state.task.id for state in daily}
            starters = {item.title.casefold() for item in CATALOGUE if item.starter}
            daily += [
                state
                for state in sorted(states, key=lambda state: state.task.rarity.rank)
                if state.task.id not in chosen and state.task.title.casefold() in starters
            ][: REGULAR_MINIMUM - len(daily)]
        return daily

    def weekly_duties(self) -> list[DutyState]:
        """Return this week's duties: today's first, then later this week, then earlier.

        A duty counts as done on a day if it was logged that day.
        """
        today = self._hub.today()
        monday = today - timedelta(days=today.weekday())
        week = [monday + timedelta(days=offset) for offset in range(7)]
        days = self._log_store.log_days()
        duties: list[DutyState] = []
        for state in self.states():
            if not state.task.is_duty:
                continue
            logged = days.get(state.task.id, set())
            duties.extend(
                DutyState(state, day, day in logged)
                for day in week
                if state.task.weekdays & weekday_bit(day)
            )

        def order(duty: DutyState) -> tuple[int, int, str]:
            if duty.day == today:
                group = 0
            elif duty.day > today:
                group = 1
            else:
                group = 2
            return group, duty.day.toordinal(), duty.task.title.casefold()

        return sorted(duties, key=order)

    def by_rarity(self, query: str = "") -> dict[Rarity, list[TaskState]]:
        """Return :meth:`find` results grouped by rarity."""
        grouped: dict[Rarity, list[TaskState]] = {rarity: [] for rarity in Rarity}
        for state in self.find(query):
            grouped[state.task.rarity].append(state)
        return grouped

    def catalogue_size(self) -> int:
        """Return how many tasks the catalogue holds."""
        return len(self.states())

    def completed_today(self) -> list[Completion]:
        """Return the catalogue tasks logged today, in the order they were done.

        The journal (which logs itself) is left out.
        """
        tasks = self._task_store.all_tasks()
        done = []
        for task_id, logged_at, xp in self._log_store.logged_on(self._hub.today()):
            task = tasks.get(task_id)
            if task is None or task.kind is TaskKind.JOURNAL:
                continue
            done.append(Completion(task, datetime.fromisoformat(logged_at), xp))
        return done

    def today_summary(self) -> tuple[int, int]:
        """Return how many catalogue tasks were logged today, and today's total XP."""
        today = self._hub.today()
        journal_id = self._task_store.journal_task().id
        count = sum(
            1
            for task_id, logged in self._log_store.log_days().items()
            if task_id != journal_id and today in logged
        )
        return count, self._log_store.xp_by_day().get(today, 0)

    # ----- adding and logging -----

    def add(
        self,
        title: str,
        rarity: Rarity,
        skills: Iterable[Skill],
        category: Category | None = None,
        weekdays: int = 0,
    ) -> Task:
        """Add your own task; it is pinned to Daily tasks (or is a duty if given days)."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise UserError("Pick at least one skill for this task to train.")
        clean = clean_text(title, "A task")
        if any(task.title.casefold() == clean.casefold() for task in self._task_store.tasks()):
            raise UserError("That task is already in the catalogue. Search for it instead.")
        task = self._task_store.insert_task(
            clean, rarity, chosen, category or guess_category(clean), starred=True,
            weekdays=weekdays,
        )  # fmt: skip
        self._hub.notify(TOPIC_TASKS)
        return task

    def copy_from_journal(self, entry_id: int) -> Task:
        """Add a journal bullet to the catalogue as a common task, guessing its skills."""
        entry = self._journal_store.journal_entry(entry_id)
        if entry is None:
            raise UserError("That bullet no longer exists.")
        text = entry.text
        return self.add(text, Rarity.COMMON, suggest_skills(text) or (DEFAULT_SKILL,))

    def log(self, task_id: int) -> Outcome:
        """Mark a task done today and award its XP."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise UserError("The journal logs itself as you write bullets.")
        today = self._hub.today()
        logged = self._log_store.log_days().get(task_id, set())
        if today in logged:
            raise UserError("Already logged today. It can be logged again tomorrow.")
        bonus = streak_bonus(run_ending(logged, today - timedelta(days=1)))
        before = self._progress.snapshot()
        awards = dict.fromkeys(task.skills, with_bonus(task.rarity.xp, bonus))
        self._log_store.set_log(task_id, today, awards)
        outcome = self._progress.outcome(before, awards, bonus, task.rarity, task)
        self._hub.notify(TOPIC_TASKS)
        return outcome

    def undo_log(self, task_id: int) -> None:
        """Take back today's log of a task, and its XP."""
        task = self._task(task_id)
        if not self._log_store.delete_log(task.id, self._hub.today()):
            raise UserError("That task isn't logged today.")
        self._hub.notify(TOPIC_TASKS)

    # ----- editing -----

    def set_schedule(self, task_id: int, weekdays: int) -> None:
        """Set the days a task is due: 0 for none, ``EVERY_DAY`` for daily."""
        self._change(task_id, weekdays=weekdays & EVERY_DAY)

    def rename(self, task_id: int, title: str) -> None:
        """Change a task's title."""
        self._change(task_id, title=clean_text(title, "A task"))

    def set_rarity(self, task_id: int, rarity: Rarity) -> None:
        """Move a task to another rarity (it changes future XP only)."""
        self._change(task_id, rarity=rarity)

    def set_starred(self, task_id: int, starred: bool) -> None:
        """Pin a task to Daily tasks, or unpin it."""
        self._change(task_id, starred=starred)

    def set_category(self, task_id: int, category: Category) -> None:
        """Move a task to another category."""
        self._change(task_id, category=category)

    def set_skills(self, task_id: int, skills: Iterable[Skill]) -> None:
        """Change which skills a task trains (at least one)."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise UserError("A task needs at least one skill.")
        self._change(task_id, skills=chosen)

    def delete(self, task_id: int) -> None:
        """Remove a task from the catalogue. XP it already earned is kept."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise UserError("The journal task can't be deleted.")
        self._task_store.archive_task(task_id)
        self._hub.notify(TOPIC_TASKS)

    def _change(self, task_id: int, **changes: Any) -> None:
        task = self._task(task_id)
        for name, value in changes.items():
            setattr(task, name, value)
        self._task_store.save_task(task)
        self._hub.notify(TOPIC_TASKS)

    def _task(self, task_id: int) -> Task:
        task = self._task_store.task(task_id)
        if task is None:
            raise UserError("That task no longer exists.")
        return task
