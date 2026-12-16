"""The phone's Records screen, Bests and Numbers, as sections of lines (no toolkit).

Each section is a heading, its lines (label, value) and what it says while it has
none. The Side Quest games' section is :func:`numbergoup.shelf.records.game_section`'s
(the games are a layer above), which the companion adds after these.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.service.book import Book
from numbergoup.wording import numbers as numbers_words
from numbergoup.wording import records as words
from numbergoup.wording import secrets as secret_words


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


def number_sections(book: Book) -> list[Section]:
    """Return Numbers: words written, when things get done, the app and the totals, as sections."""
    numbers = book.numbers.numbers()
    words_tiles = numbers_words.word_tiles(numbers, book.today())
    hours = numbers_words.hour_tiles(numbers.hours, book.today())
    return [
        Section(
            numbers_words.WORDS,
            tuple(map(words.tile_line, words_tiles)) if numbers.words.total else (),
            numbers_words.NO_WORDS,
        ),
        Section(
            numbers_words.HOURS,
            tuple(map(words.tile_line, hours)) if numbers.hours.tasks else (),
            numbers_words.NO_HOURS,
        ),
        Section(
            numbers_words.IN_THE_APP,
            tuple(map(words.tile_line, numbers_words.usage_tiles(numbers, book.today()))),
        ),
        Section(
            numbers_words.TOTALS, tuple(map(words.tile_line, numbers_words.total_tiles(numbers)))
        ),
    ]


def secret_sections(book: Book) -> list[Section]:
    """Return Secrets: every secret, found (what found it, when) or ``???``, as one section."""
    found = book.secrets.found()
    return [
        Section(
            secret_words.found_text(len(found)),
            secret_words.secret_lines(found, book.today()),
        )
    ]
