"""The Quest Board's records: quests finished, milestones reached, steps done, the quest streak.

Worked out from the quests' steps as they are (each ticked step keeps the day it was
done), so two synced devices agree and un-ticking a step takes its record back. A
deleted quest's steps go with it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.quest_board import QuestState
from numbergoup.domain.streaks import current_streak, longest_streak

RECENT_QUESTS = 5
"""How many of the quests finished last the records list."""


@dataclass(frozen=True)
class QuestRecords:
    """The Quest Board's bests and totals."""

    finished: int = 0
    milestones: int = 0
    steps_done: int = 0
    steps_total: int = 0
    xp: int = 0
    best_day: int = 0
    """The most steps ticked off in one day."""
    best_day_date: date | None = None
    current_streak: int = 0
    """Days running with a step ticked off (today, or ending yesterday)."""
    longest_streak: int = 0
    longest_streak_end: date | None = None
    recent: tuple[tuple[str, date], ...] = field(default=())
    """The quests finished last, newest first: their titles and the day each was finished."""
    today_steps: int = 0
    prior_best_day: int = 0
    """The most steps ticked off on a day before today."""


def quest_records(states: Iterable[QuestState], today: date) -> QuestRecords:
    """Work out the Quest Board's records from every quest's ``states`` on ``today``."""
    states = list(states)
    per_day = Counter(step.done for state in states for step in state.steps if step.done)
    finished = sorted(
        ((state.quest.title, day) for state in states if (day := state.finished_on) is not None),
        key=lambda item: item[1],
        reverse=True,
    )
    best_day = max(per_day, key=lambda day: (per_day[day], day), default=None)
    longest, longest_end = longest_streak(per_day)
    return QuestRecords(
        finished=len(finished),
        milestones=sum(
            stage.milestone and stage.finished for state in states for stage in state.stages
        ),
        steps_done=sum(per_day.values()),
        steps_total=sum(state.total for state in states),
        xp=sum(state.xp for state in states),
        best_day=per_day[best_day] if best_day is not None else 0,
        best_day_date=best_day,
        current_streak=current_streak(set(per_day), today),
        longest_streak=longest,
        longest_streak_end=longest_end,
        recent=tuple(finished[:RECENT_QUESTS]),
        today_steps=per_day[today],
        prior_best_day=max((n for day, n in per_day.items() if day < today), default=0),
    )
