"""What Records' Numbers say, as tiles (shared by both UIs, no toolkit).

Four sections: the words you've written, when you get things done, what you've done in
the app (clicks, keys pressed ...) and the all-time totals. The desktop shows them as
tiles; the phone as lines (:func:`numbergoup.wording.records.tile_line`).
"""

from __future__ import annotations

from datetime import date, datetime

from numbergoup.domain.hours import Hours, hour_text
from numbergoup.domain.usage import CLICKS, KEYS, MINUTES, OPENS, VISITS
from numbergoup.domain.words import WordStats, vowels_in
from numbergoup.service.numbers import Numbers
from numbergoup.wording.records import Tile, unit, when

WORDS = "WORDS"
HOURS = "WHEN YOU GET THINGS DONE"
IN_THE_APP = "IN THE APP"
TOTALS = "ALL TIME"

BESTS, NUMBERS, CHARTS, SECRETS = "bests", "numbers", "charts", "secrets"
TABS = {BESTS: "Bests", NUMBERS: "Numbers", CHARTS: "Charts", SECRETS: "Secrets"}
"""Records' tabs on the desktop, by key."""
PHONE_TABS = {key: name for key, name in TABS.items() if key != CHARTS}
"""Records' tabs on the phone: its charts are still to come."""
TAB_TIPS = {
    BESTS: "Streaks, personal bests, the Quest Board's records and the games'",
    NUMBERS: "Everything counted: your words, when you get things done, the app, the totals",
    CHARTS: "Your tasks, XP, stats, writing and money over the days, months and years",
    SECRETS: "Things you've done that the app never mentions until you do them",
}

NO_WORDS = "Write in the journal or a note: your words are counted here."
NO_HOURS = "Finish a task: when you get things done shows up here."
COUNTING_OFF = "Nothing new is counted. Turn it back on in Settings."
COUNTING_ON = "Count clicks, keys and time in the app"
"""The setting's name, on both devices."""
COUNTING_TIP = (
    "Only how many, never which key or what was clicked; kept in your profile and never"
    " sent anywhere but your own devices. Off on one device is off on both."
)
NOTHING = "—"
LANGUAGES_SHOWN = 3
"""How many languages a tile names (more get an ellipsis)."""


def _letters(word: str) -> str:
    return f"{len(word.replace(chr(39), ''))} letters"


def word_tiles(numbers: Numbers, today: date) -> list[Tile]:
    """Return the words written: how many, the favourite, the longest, the languages."""
    words: WordStats = numbers.words
    favourite, uses = words.favourite or (NOTHING, 0)
    shown = ", ".join(words.languages[:LANGUAGES_SHOWN])
    more = "…" if len(words.languages) > LANGUAGES_SHOWN else ""
    return [
        Tile(
            "WORDS WRITTEN",
            f"{words.total:,}",
            unit(words.total, "word"),
            f"{words.distinct:,} different",
        ),
        Tile(
            "MOST IN A DAY",
            f"{numbers.best_day_words:,}",
            unit(numbers.best_day_words, "word"),
            when(numbers.best_day_words_date, today),
        ),
        Tile(
            "FAVOURITE WORD",
            favourite,
            "",
            f"used {uses:,} {unit(uses, 'time')}" if uses else "none yet",
        ),
        Tile(
            "LONGEST WORD",
            words.longest or NOTHING,
            "",
            _letters(words.longest) if words.longest else "none yet",
        ),
        Tile(
            "MOST VOWELS",
            words.most_vowels or NOTHING,
            "",
            f"{vowels_in(words.most_vowels)} vowels" if words.most_vowels else "none yet",
        ),
        Tile("LANGUAGES", str(len(words.languages)), "written", shown + more or "none yet"),
    ]


def _clock(at: datetime | None) -> str:
    return NOTHING if at is None else f"{at:%H:%M}"


def _on(at: datetime | None, today: date) -> str:
    return "none yet" if at is None else when(at.date(), today)


def hour_tiles(hours: Hours, today: date) -> list[Tile]:
    """Return when tasks get done: the kind of adventurer, the favourite hour, the extremes."""
    hour = NOTHING if hours.favourite_hour is None else hour_text(hours.favourite_hour)
    share = f"{hours.early:,} early, {hours.late:,} late"
    return [
        Tile("YOU ARE A", hours.kind or NOTHING, "", share),
        Tile("FAVOURITE HOUR", hour, "", f"busiest on {hours.busiest_weekday or NOTHING}"),
        Tile("EARLIEST TASK", _clock(hours.earliest), "", _on(hours.earliest, today)),
        Tile("LATEST TASK", _clock(hours.latest), "", _on(hours.latest, today)),
    ]


def _played(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    return f"{hours:,} h {rest // 60} min played" if hours else f"{rest // 60} min played"


def _open_for(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return f"open {hours:,} h {rest} min" if hours else f"open {rest} min"


def usage_tiles(numbers: Numbers, today: date) -> list[Tile]:
    """Return what's done in the app: clicks (and the most in a day), keys, opens, pages.

    With counting turned off, a last tile says so.
    """
    count = numbers.usage.get
    most, on = numbers.busiest_clicks
    return [
        Tile(
            "CLICKS",
            f"{count(CLICKS, 0):,}",
            unit(count(CLICKS, 0), "click"),
            f"most in a day: {most:,}, {when(on, today)}" if on else "and counting",
        ),
        Tile("KEYS PRESSED", f"{count(KEYS, 0):,}", unit(count(KEYS, 0), "key"), "typing counts"),
        Tile(
            "TIMES OPENED",
            f"{count(OPENS, 0):,}",
            "time" if count(OPENS, 0) == 1 else "times",
            _open_for(count(MINUTES, 0)),
        ),
        Tile(
            "PAGES OPENED",
            f"{count(VISITS, 0):,}",
            unit(count(VISITS, 0), "page"),
            "and tabs, and windows",
        ),
        *([] if numbers.counting else [Tile("COUNTING", "Off", "", COUNTING_OFF)]),
    ]


def total_tiles(numbers: Numbers) -> list[Tile]:
    """Return the all-time totals: days, XP, writing, the calendar, quests, money, games."""
    count = numbers.counts.get
    return [
        Tile(
            "DAYS ACTIVE",
            f"{count('days', 0):,}",
            unit(count("days", 0), "day"),
            f"{count('xp', 0):,} XP earned",
        ),
        Tile(
            "JOURNAL",
            f"{count('journal', 0):,}",
            unit(count("journal", 0), "bullet"),
            f"{count('notes', 0):,} notes, {count('day_notes', 0):,} day notes",
        ),
        Tile("EVENTS", f"{count('events', 0):,}", "added", "on the calendar"),
        Tile("QUEST STEPS", f"{count('steps', 0):,}", "done", "on the Quest Board"),
        Tile(
            "MONEY",
            f"{count('money', 0):,}",
            "entry" if count("money", 0) == 1 else "entries",
            "in the Coffers",
        ),
        Tile(
            "SIDE QUESTS",
            f"{count('games', 0):,}",
            unit(count("games", 0), "game"),
            _played(count("game_seconds", 0)),
        ),
    ]
