"""Suggestions once the dailies are done: default tasks you don't have, to do as well.

When every daily is done, the board offers a few more everyday things from the
catalogue (the routine survey's ideas) that may have been done today, or could be.
They're dealt for the day from a seeded shuffle, so the computer and the phone show
the same ones, and :meth:`SuggestionService.reroll` deals others (the count is a
shared setting). Weekly, monthly and yearly tasks are left out: they belong to a day
of their own.

Doing one makes it one of your tasks, unpinned (so it can come up as a challenge),
and logs it done today with its XP and coin.
"""

from __future__ import annotations

import random

from numbergoup.catalogue import CATALOGUE, CatalogueItem
from numbergoup.domain.progress import Outcome
from numbergoup.domain.routine import SCHEDULED, question
from numbergoup.domain.settings import SUGGESTION_REROLL
from numbergoup.service.hub import TOPIC_TASKS, Hub
from numbergoup.service.routine import RoutineService
from numbergoup.service.tasks import TaskService

SUGGESTION_COUNT = 5
"""How many suggestions are offered at a time."""


class SuggestionService:
    """Deals the day's suggestions, deals others on request, and does one."""

    def __init__(self, hub: Hub, tasks: TaskService, routine: RoutineService) -> None:
        """Suggest from the catalogue what ``routine`` says you don't have; log with ``tasks``."""
        self._hub = hub
        self._tasks = tasks
        self._routine = routine

    def today(self) -> list[CatalogueItem]:
        """Return today's suggestions: default everyday tasks that aren't yours yet."""
        pool = [
            item
            for item in CATALOGUE
            if question(item.question).plan not in SCHEDULED
            and not item.weekday
            and not self._routine.has(item.title)
        ]
        pool.sort(key=lambda item: item.title.casefold())  # the same order on every device
        seed = f"suggestions|{self._hub.today().isoformat()}|{self._reroll_count()}"
        dealt = random.Random(seed)  # noqa: S311 - suggestions, not a secret: seeded to repeat  # nosec B311
        dealt.shuffle(pool)
        return pool[:SUGGESTION_COUNT]

    def reroll(self) -> None:
        """Deal other suggestions for today."""
        self._hub.set_setting(
            SUGGESTION_REROLL,
            {"day": self._hub.today().isoformat(), "count": self._reroll_count() + 1},
        )
        self._hub.notify(TOPIC_TASKS)

    def do(self, title: str) -> Outcome:
        """Make suggestion ``title`` one of your tasks, log it done today; return what it earned.

        Raises:
            UserError: If it isn't a default task, or you already have it.
        """
        with self._hub.database.transaction():  # added and logged in one save
            task = self._routine.adopt(title)
            return self._tasks.log(task.id)

    def _reroll_count(self) -> int:
        stored = self._hub.setting(SUGGESTION_REROLL, {})
        if isinstance(stored, dict) and stored.get("day") == self._hub.today().isoformat():
            count = stored.get("count", 0)
            return count if isinstance(count, int) and 0 <= count < 10_000 else 0
        return 0
