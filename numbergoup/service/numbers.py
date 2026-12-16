"""Records' Numbers: everything counted, worked out from what's kept (no toolkit).

Words written (:mod:`numbergoup.domain.words`), when tasks get done
(:mod:`numbergoup.domain.hours`) and the all-time totals, read fresh each time Numbers
is shown, so they follow every change and every sync with nothing of their own to keep.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from numbergoup.domain.hours import Hours, hours_of
from numbergoup.domain.usage import CLICKS
from numbergoup.domain.words import WordStats, stats_of, words_in
from numbergoup.games.arcade.scores import GAME, build
from numbergoup.service.hub import Hub
from numbergoup.service.usage import UsageService
from numbergoup.storage.ledger import LedgerStore
from numbergoup.storage.logs import LogStore
from numbergoup.storage.tallies import TallyStore


@dataclass(frozen=True)
class Numbers:
    """Everything counted."""

    words: WordStats = field(default_factory=WordStats)
    best_day_words: int = 0
    """The most words written on one day (the journal and the calendar's day notes)."""
    best_day_words_date: date | None = None
    hours: Hours = field(default_factory=Hours)
    counts: dict[str, int] = field(default_factory=dict)
    """The totals: ``journal``, ``notes``, ``day_notes``, ``events``, ``money``, ``steps``,
    ``days``, ``xp``, ``games`` and ``game_seconds``."""
    usage: dict[str, int] = field(default_factory=dict)
    """What's done in the app, by counter (:data:`~numbergoup.domain.usage.COUNTERS`)."""
    busiest_clicks: tuple[int, date | None] = (0, None)
    """The most clicks in one day, and the day."""
    counting: bool = True
    """Whether what's done in the app is being counted (it can be turned off)."""


class NumbersService:
    """Works out Records' Numbers."""

    def __init__(self, hub: Hub, usage: UsageService) -> None:
        """Work with ``hub``'s database, and ``usage``'s counts of what's done in the app."""
        self._usage = usage
        self._tallies = TallyStore(hub.database)
        self._logs = LogStore(hub.database)
        self._ledger = LedgerStore(hub.database)
        self._kept: tuple[tuple[object, ...], WordStats, tuple[int, date | None]] | None = None

    def _words(self) -> tuple[WordStats, tuple[int, date | None]]:
        """Return the words' numbers and the most written in a day (kept till the words change).

        Counting every word takes a while once there are years of them, and Records is
        redrawn after every change, mostly not to the writing.
        """
        mark = self._tallies.writing_mark()
        if self._kept is not None and self._kept[0] == mark:
            return self._kept[1], self._kept[2]
        pieces = [(day, text, words_in(text)) for day, text in self._tallies.writing()]
        per_day: Counter[date] = Counter()
        for day, _text, found in pieces:
            if day is not None:
                per_day[day] += len(found)
        best = max(per_day, key=lambda day: (per_day[day], day), default=None)
        stats = stats_of((text, found) for _day, text, found in pieces)
        best_day = (per_day[best], best) if best is not None else (0, None)
        self._kept = (mark, stats, best_day)
        return stats, best_day

    def numbers(self) -> Numbers:
        """Count everything."""
        words, best_day = self._words()
        played = build(self._ledger.entries(GAME)).played
        counts = self._tallies.counts()
        counts["xp"] = sum(self._logs.skill_xp().values())
        counts["games"] = len(played)
        counts["game_seconds"] = round(sum(game.seconds for game in played))
        return Numbers(
            words=words,
            best_day_words=best_day[0],
            best_day_words_date=best_day[1],
            hours=hours_of(self._tallies.logged_times()),
            counts=counts,
            usage=self._usage.totals(),
            counting=self._usage.counting,
            busiest_clicks=max(
                ((counts.get(CLICKS, 0), day) for day, counts in self._usage.days().items()),
                default=(0, None),
            ),
        )
