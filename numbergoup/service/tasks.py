"""The task catalogue: browsing it, logging tasks done, and editing tasks."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from numbergoup.catalogue import REGULAR_WINDOW_DAYS, guess_category
from numbergoup.domain.categories import Category
from numbergoup.domain.completions import Completion
from numbergoup.domain.dated import fits
from numbergoup.domain.duties import dated_duties, weekly_duties
from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.domain.skills import (
    DEFAULT_SKILL,
    Skill,
    ordered_skills,
    split_xp,
    suggest_skills,
)
from numbergoup.domain.streaks import (
    current_streak,
    longest_streak,
    run_ending,
    streak_bonus,
    with_bonus,
)
from numbergoup.domain.tasks import DutyState, Task, TaskKind, TaskState
from numbergoup.domain.text import clean_text, now_on
from numbergoup.games.coin import is_critical
from numbergoup.service.hub import TOPIC_TASKS, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.journal import JournalStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.tasks import TaskStore

BOARD_LEAST = 2
"""The fewest tasks on Daily tasks for finishing them all to count as clearing the board."""


class TaskService:
    """Finds, logs and edits tasks in the catalogue."""

    def __init__(self, hub: Hub, progress: ProgressService) -> None:
        """Work with ``hub``; ``progress`` reports what logging a task earned."""
        self._hub = hub
        self._progress = progress
        self._task_store = TaskStore(hub.database)
        self._log_store = LogStore(hub.database, hub.local_now)
        self._journal_store = JournalStore(hub.database, hub.local_now)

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
                    bonus_percent=streak_bonus(run_ending(logged, today - timedelta(days=1)) + 1),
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
            [task.title, task.category.label, task.category.words, task.rarity.value]
        ).casefold()
        return all(word in haystack for word in words)

    def find(
        self, query: str = "", category: Category | None = None, rarity: Rarity | None = None
    ) -> list[TaskState]:
        """Search the whole catalogue.

        Args:
            query: Words that must all appear in the title, category or rarity.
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

        Weekly, monthly and yearly duties are left out (they have their own lists). A
        search looks through all your tasks instead.
        """
        if query.strip():
            return self.find(query, category, rarity)
        states = [
            state
            for state in self.states()
            if not state.task.is_scheduled and self._matches(state, [], category, rarity)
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
        return daily

    def weekly_duties(self) -> list[DutyState]:
        """Return this week's duties: today's first, then missed ones, then later this week.

        See :mod:`~numbergoup.domain.duties` for when one is done, missed or shown.
        """
        logs, made = self._log_store.log_days(), self._task_store.created_days()
        return weekly_duties(self.states(), logs, made, self._hub.today())

    def monthly_tasks(self) -> list[DutyState]:
        """Return this month's monthly tasks, ordered as :meth:`weekly_duties`."""
        return dated_duties(self.states(), self._log_store.log_days(), self._hub.today(),
                            yearly=False)  # fmt: skip

    def yearly_tasks(self) -> list[DutyState]:
        """Return this year's yearly tasks, ordered as :meth:`weekly_duties`."""
        return dated_duties(self.states(), self._log_store.log_days(), self._hub.today(),
                            yearly=True)  # fmt: skip

    def due_today(self) -> list[DutyState]:
        """Return the weekly, monthly and yearly duties due today, done or not."""
        today, states = self._hub.today(), self.states()
        logs, made = self._log_store.log_days(), self._task_store.created_days()
        every = [
            *weekly_duties(states, logs, made, today),
            *dated_duties(states, logs, today, yearly=False),
            *dated_duties(states, logs, today, yearly=True),
        ]
        return [duty for duty in every if duty.day == today]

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
        *,
        dated: tuple[int, int] = (0, 0),
    ) -> Task:
        """Add your own task; it is pinned to Daily tasks (or is a duty if given days).

        ``dated`` makes it monthly or yearly instead: ``(month_day, month)``, the month
        0 for monthly (:mod:`~numbergoup.domain.dated`).
        """
        if dated != (0, 0) and not fits(*dated):
            raise UserError("Pick a day the month has.")
        chosen = ordered_skills(skills)
        if not chosen:
            raise UserError("Pick at least one stat for this task to train.")
        clean = clean_text(title, "A task")
        if any(task.title.casefold() == clean.casefold() for task in self._task_store.tasks()):
            raise UserError("That task is already in the catalogue. Search for it instead.")
        task = self._task_store.insert_task(
            clean, rarity, chosen, category or guess_category(clean), starred=True,
            weekdays=0 if dated[0] else weekdays, dated=dated,
            created_at=now_on(self._hub.today()),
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
        bonus = streak_bonus(run_ending(logged, today - timedelta(days=1)) + 1)
        first = not any(today in days for days in self._log_store.log_days().values())
        before = self._progress.snapshot()
        xp = 0 if self._paid_today(task) else with_bonus(task.rarity.xp, bonus)
        self._log_store.set_log(task_id, today, split_xp(xp, task.skills))
        outcome = replace(
            self._progress.outcome(before, xp, bonus, task.rarity, task),
            critical=is_critical(task.title, today),
            first_today=first,
            board_cleared=self._board_cleared(task_id),
        )
        self._hub.notify(TOPIC_TASKS)
        return outcome

    def _paid_today(self, task: Task) -> bool:
        """Return whether another task of the same title (a copy, or one deleted) paid today.

        A task pays once a day by its title, so making it again can't earn twice; it's
        still logged, just for nothing (and its coin isn't paid twice either).
        """
        title, today = task.title.casefold(), self._hub.today()
        tasks = self._task_store.all_tasks()
        return any(
            other != task.id and today in days and tasks[other].title.casefold() == title
            for other, days in self._log_store.log_days().items()
            if other in tasks
        )

    def _board_cleared(self, task_id: int) -> bool:
        """Return whether ``task_id`` was on Daily tasks and every task there is now done."""
        board = self.daily()
        on_board = any(state.task.id == task_id for state in board)
        return on_board and len(board) >= BOARD_LEAST and all(state.done_today for state in board)

    def undo_log(self, task_id: int) -> None:
        """Take back today's log of a task, and its XP."""
        task = self._task(task_id)
        if not self._log_store.delete_log(task.id, self._hub.today()):
            raise UserError("That task isn't logged today.")
        self._hub.notify(TOPIC_TASKS)

    # ----- editing -----

    def set_schedule(self, task_id: int, weekdays: int) -> None:
        """Set the days a task is due: 0 for none, ``EVERY_DAY`` for daily (not dated now)."""
        self._change(task_id, weekdays=weekdays & EVERY_DAY, month_day=0, month=0, due_from=None)

    def set_dated(self, task_id: int, month_day: int, month: int = 0) -> None:
        """Make a task due monthly on ``month_day``, or yearly on it in ``month``, from today.

        Its weekdays are cleared: a task repeats one way at a time.
        """
        if not fits(month_day, month):
            raise UserError("Pick a day the month has.")
        self._change(task_id, weekdays=0, month_day=month_day, month=month,
                     due_from=self._hub.today())  # fmt: skip

    def rename(self, task_id: int, title: str) -> None:
        """Change a task's title."""
        self._change(task_id, title=clean_text(title, "A task"))

    def set_rarity(self, task_id: int, rarity: Rarity) -> None:
        """Move a task to another rarity (it changes future XP only)."""
        self._change(task_id, rarity=rarity)

    def set_starred(self, task_id: int, starred: bool) -> None:
        """Pin a task to Daily tasks, or unpin it."""
        self._change(task_id, starred=starred)

    def set_skills(self, task_id: int, skills: Iterable[Skill]) -> None:
        """Choose which stats a task trains from now on (past XP stays where it was)."""
        chosen = ordered_skills(skills)
        if not chosen:
            raise UserError("A task trains at least one stat.")
        self._change(task_id, skills=chosen)

    def set_category(self, task_id: int, category: Category) -> None:
        """Move a task to another category."""
        self._change(task_id, category=category)

    def delete(self, task_id: int) -> None:
        """Remove a task from the catalogue. XP it already earned is kept."""
        task = self._task(task_id)
        if task.kind is TaskKind.JOURNAL:
            raise UserError("The journal task can't be deleted.")
        self._task_store.archive_task(task_id)
        self._hub.notify(TOPIC_TASKS)

    def clear_all(self) -> int:
        """Remove every task (the journal stays), to start a new set; return how many went.

        It works like :meth:`delete` for each: XP, levels, stats and Records keep what
        the tasks earned, and the phone deletes them too at the next sync.
        """
        count = self._task_store.archive_all_but(self._task_store.journal_task().id)
        self._hub.notify(TOPIC_TASKS)
        return count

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
