"""Today's challenges: a few random tasks from the rest of the catalogue."""

from __future__ import annotations

import random

from numbergoup.catalogue import CHALLENGE_COUNT, CHALLENGE_WEIGHTS
from numbergoup.domain.settings import CHALLENGE_REROLL
from numbergoup.domain.tasks import TaskState
from numbergoup.service.hub import TOPIC_TASKS, Hub
from numbergoup.service.tasks import TaskService


class ChallengeService:
    """Deals the day's challenges, and deals a new set on request."""

    def __init__(self, hub: Hub, tasks: TaskService) -> None:
        """Pick from ``tasks``, leaving out what's already in Daily tasks."""
        self._hub = hub
        self._tasks = tasks

    def today(self) -> list[TaskState]:
        """Return today's handful of random challenges from the rest of the catalogue.

        The set is fixed for the day (and survives logging tasks) until
        :meth:`reroll` deals a new one. Rarer tasks are more likely.
        """
        taken = {state.task.id for state in self._tasks.daily()}
        pool = [
            state
            for state in self._tasks.states()
            if state.task.id not in taken and not state.task.is_scheduled
        ]
        seed = f"{self._hub.today().isoformat()}|{self._reroll_count()}"
        # Not security-sensitive: a repeatable shuffle for picking today's challenges.
        generator = random.Random(seed)  # noqa: S311 - a game's picks, not a secret: seeded to repeat
        # By title, not id: ids differ between linked devices, titles don't.
        pool.sort(key=lambda state: (state.task.title.casefold(), state.task.title))
        keyed = [
            (generator.random() ** (1 / CHALLENGE_WEIGHTS[state.task.rarity]), state)
            for state in pool
        ]
        keyed.sort(key=lambda pair: -pair[0])
        return [state for _, state in keyed[:CHALLENGE_COUNT]]

    def reroll(self) -> None:
        """Deal a new set of challenges for today."""
        self._hub.set_setting(
            CHALLENGE_REROLL,
            {"day": self._hub.today().isoformat(), "count": self._reroll_count() + 1},
        )
        self._hub.notify(TOPIC_TASKS)

    def _reroll_count(self) -> int:
        stored = self._hub.setting(CHALLENGE_REROLL, {})
        if isinstance(stored, dict) and stored.get("day") == self._hub.today().isoformat():
            return int(stored.get("count", 0))
        return 0
