"""What a change is celebrated for: streaks reaching a mark, totals going up, records broken.

A :class:`Standing` is everything compared, taken before a change and after it;
:func:`milestones` and :func:`broken` say what went up between the two. Each fires
once: as the number first passes its mark (or today first passes the best of earlier
days), never again on the same change.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from numbergoup.domain.milestones import Milestone, count_milestone, streak_milestone
from numbergoup.domain.progress import BrokenRecord, Records
from numbergoup.domain.quest_records import QuestRecords
from numbergoup.domain.tasks import Task, TaskKind

TASKS_DONE = "tasks done"
STEPS_DONE = "quest steps done"
QUESTS_DONE = "quests finished"
BULLETS = "journal bullets written"
DAYS_ACTIVE = "days active"
WORDS = "words written"


@dataclass(frozen=True)
class Standing:
    """Everything a change is compared on: the records, the Quest Board's, the totals."""

    records: Records
    quests: QuestRecords
    totals: Mapping[str, int] = field(default_factory=dict)
    """Totals by what's counted (:data:`TASKS_DONE` ...); one left out isn't compared."""


def milestones(before: Standing, after: Standing, task: Task | None = None) -> list[Milestone]:
    """Return the streaks and totals that reached a mark from ``before`` to ``after``.

    ``task`` is the task just done, if one was: its own streak counts too.
    """
    old, new = before.records, after.records
    found = [
        streak_milestone("Day streak", old.current_streak, new.current_streak),
        streak_milestone("Journal streak", old.journal_streak, new.journal_streak),
        streak_milestone(
            "Quest streak", before.quests.current_streak, after.quests.current_streak
        ),
    ]
    if task is not None and task.kind is not TaskKind.JOURNAL:  # (that's the journal streak)
        found.append(
            streak_milestone(
                task.title,
                old.streaks_now.get(task.id, 0),
                new.streaks_now.get(task.id, 0),
                weeks=task.is_duty,
                begins=task.is_duty,  # a daily task's second day is the day streak's news
            )
        )
    for name, total in after.totals.items():
        if name in before.totals:
            found.append(count_milestone(name, before.totals[name], total))
    return [milestone for milestone in found if milestone is not None]


def broken(before: Standing, after: Standing) -> list[BrokenRecord]:
    """Return the records broken from ``before`` to ``after``, each said once."""
    old, new = before.records, after.records
    beaten = old.beaten_by(new)
    if old.journal_longest and new.journal_longest > old.journal_longest:
        beaten.append(
            BrokenRecord("Longest journal streak", new.journal_longest, "days", streak=True)
        )
    if new.prior_best_journal and old.today_journal <= new.prior_best_journal < new.today_journal:
        beaten.append(BrokenRecord("Most journal bullets in a day", new.today_journal))
    quests, now = before.quests, after.quests
    if quests.longest_streak and now.longest_streak > quests.longest_streak:
        beaten.append(
            BrokenRecord("Longest quest streak", now.longest_streak, "days", streak=True)
        )
    if now.prior_best_day and quests.today_steps <= now.prior_best_day < now.today_steps:
        beaten.append(BrokenRecord("Most quest steps in a day", now.today_steps))
    return beaten
