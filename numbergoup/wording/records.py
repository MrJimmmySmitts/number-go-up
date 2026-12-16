"""What the Records section says, as tiles and lines (shared by both UIs, no toolkit).

Records gathers every record in one place: the streaks (every day, the journal, the
Quest Board, each task's and each weekly duty's), the personal bests, the Quest
Board's records and the Side Quest games' (those are
:mod:`numbergoup.shelf.records`'). The desktop shows a section's figures as tiles;
the phone as lines (:func:`tile_line`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from numbergoup.domain.progress import Records
from numbergoup.domain.quest_records import QuestRecords
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.text import short_date
from numbergoup.wording.prizes import plural

STREAKS = "STREAKS"
TASK_STREAKS = "TOP STREAKS"
WEEKLY_STREAKS = "WEEKLY STREAKS"
BESTS = "PERSONAL BESTS"
QUESTS = "QUEST BOARD"
GAMES = "SIDE QUESTS"

NO_TASK_STREAKS = "Log a task two days running to start a streak."
NO_WEEKLY_STREAKS = "Do a weekly duty two weeks running to start a weekly streak."
NO_QUESTS = "Tick off a quest's steps on the Quest Board to set its records."
NO_GAMES = "Play a Side Quest: its best games show up here."
FINISHED = "Finished"


@dataclass(frozen=True)
class Tile:
    """One record: what it is, its figure and unit, and a line under it."""

    title: str
    value: str
    unit: str
    detail: str


def when(day: date | None, today: date) -> str:
    """Return the day a record was set: ``today``, a short date, or a dash for none yet."""
    return "—" if day is None else ("today" if day == today else short_date(day))


def _longest(longest: int, current: int, end: date | None, today: date) -> str:
    if not longest:
        return "none yet"
    return "still going" if current == longest else f"ended {when(end, today)}"


def streak_tiles(records: Records, quests: QuestRecords, today: date) -> list[Tile]:
    """Return the streaks: every day (and its longest), the journal's and the Quest Board's."""
    return [
        Tile("CURRENT STREAK", str(records.current_streak), "days",
             f"best {records.longest_streak}"),
        Tile("LONGEST STREAK", str(records.longest_streak), "days",
             _longest(records.longest_streak, records.current_streak,
                      records.longest_streak_end, today)),
        Tile("JOURNAL STREAK", str(records.journal_streak), "days",
             f"best {records.journal_longest}"),
        Tile("QUEST STREAK", str(quests.current_streak), "days",
             f"best {quests.longest_streak}"),
    ]  # fmt: skip


def best_tiles(records: Records, today: date) -> list[Tile]:
    """Return the personal bests: the best day for XP and for tasks, the journal, the total."""
    return [
        Tile("BEST DAY", f"{records.best_day_xp:,}", "XP", when(records.best_day_xp_date, today)),
        Tile("BUSIEST DAY", str(records.best_day_tasks), "tasks",
             when(records.best_day_tasks_date, today)),
        Tile("JOURNAL BEST", str(records.best_journal), "bullets",
             when(records.best_journal_date, today)),
        Tile("TASKS LOGGED", f"{records.total_logged:,}", "all time",
             f"{records.by_rarity[Rarity.LEGENDARY]} legendary"),
    ]  # fmt: skip


def quest_tiles(quests: QuestRecords, today: date) -> list[Tile]:
    """Return the Quest Board's records: quests finished, milestones, steps, the best day."""
    return [
        Tile("QUESTS FINISHED", f"{quests.finished:,}", unit(quests.finished, "quest"),
             f"{quests.xp:,} XP earned"),
        Tile("MILESTONES", f"{quests.milestones:,}", "reached", "all quests"),
        Tile("STEPS DONE", f"{quests.steps_done:,}", unit(quests.steps_done, "step"),
             f"of {quests.steps_total:,}"),
        Tile("BEST QUEST DAY", str(quests.best_day), unit(quests.best_day, "step"),
             when(quests.best_day_date, today)),
    ]  # fmt: skip


def unit(count: int, word: str) -> str:
    """Return ``word`` for one of it, else with an s: a tile's unit."""
    return word if count == 1 else f"{word}s"


def tile_line(tile: Tile) -> tuple[str, str]:
    """Return a tile as one line, (label, value), for a list: ``Best day``, ``1,240 XP · Mon``."""
    figure = f"{tile.value} {tile.unit}" if tile.unit else tile.value
    return tile.title.capitalize(), f"{figure}  ·  {tile.detail}"


def streak_text(longest: int, current: int, unit: str) -> str:
    """Return a task's streak as a line says it: ``now 3 · best 5 days`` (``best 5 days``)."""
    best = f"best {plural(longest, unit)}"
    return f"now {current}  ·  {best}" if current else best


def finished_text(day: date, today: date) -> str:
    """Return when a quest was finished, for its line under the Quest Board's records."""
    return f"{FINISHED} {when(day, today)}"
