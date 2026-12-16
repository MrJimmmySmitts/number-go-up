"""The phone's Records screen, as sections of lines (no toolkit), read from a :class:`Book`.

Each section is a heading, its lines (label, value) and what it says while it has
none. The Side Quest games' section is :func:`numbergoup.shelf.records.game_section`'s
(the games are a layer above), which the companion adds after these.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.service.book import Book
from numbergoup.wording import records as words


@dataclass(frozen=True)
class Section:
    """One part of the Records screen: a heading, (label, value) lines, and an empty note."""

    heading: str
    lines: tuple[tuple[str, str], ...]
    empty: str = ""


def record_sections(book: Book) -> list[Section]:
    """Return the streaks, personal bests and the Quest Board's records, as sections."""
    records, quests = book.progress.records(), book.progress.quest_records()
    today = book.today()
    streaks = [words.tile_line(t) for t in words.streak_tiles(records, quests, today)]
    tasks = tuple(
        (task.title, words.streak_text(longest, now, "day"))
        for task, longest, now in records.top_streaks
    )
    weekly = tuple(
        (task.title, words.streak_text(longest, now, "week"))
        for task, longest, now in records.weekly_streaks
    )
    bests = [words.tile_line(t) for t in words.best_tiles(records, today)]
    bests += [(rarity.label, f"{count:,}") for rarity, count in records.by_rarity.items() if count]
    finished = tuple((title, words.finished_text(day, today)) for title, day in quests.recent)
    quest_lines = [words.tile_line(t) for t in words.quest_tiles(quests, today)]
    return [
        Section(words.STREAKS, tuple(streaks)),
        Section(words.TASK_STREAKS, tasks, words.NO_TASK_STREAKS),
        Section(words.WEEKLY_STREAKS, weekly, words.NO_WEEKLY_STREAKS),
        Section(words.BESTS, tuple(bests)),
        Section(
            words.QUESTS, (*quest_lines, *finished) if quests.steps_total else (), words.NO_QUESTS
        ),
    ]
