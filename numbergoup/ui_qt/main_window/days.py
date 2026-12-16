"""Noticing the day change at midnight, and the journal reaching a rarer tier today."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer

if TYPE_CHECKING:
    from numbergoup.domain.journal import JournalState
    from numbergoup.domain.progress import Outcome
    from numbergoup.service.book import Book

DAY_CHECK_MS = 30_000


class DayWatch(QObject):
    """Checks the date every so often and reports when it has rolled over."""

    def __init__(
        self,
        parent: QObject,
        book: Book,
        new_day: Callable[[date, date], None],
    ) -> None:
        """Call ``new_day(previous, today)`` when ``book``'s day moves on."""
        super().__init__(parent)
        self._book = book
        self._new_day = new_day
        self._known = book.today()
        self._timer = QTimer(self)  # owned by the watch: never outlives it
        self._timer.timeout.connect(self.check)
        self._timer.start(DAY_CHECK_MS)

    def check(self) -> None:
        """Roll over if it's a new day."""
        today = self._book.today()
        if today != self._known:
            previous, self._known = self._known, today
            self._new_day(previous, today)

    def stop(self) -> None:
        """Stop checking (the window is closing)."""
        self._timer.stop()


class JournalTierWatch:
    """Notices the journal reaching a rarer tier than it had today, once each time.

    And a bullet that broke a record or reached a milestone (a streak, the words
    written), once each.
    """

    def __init__(self, book: Book) -> None:
        """Start from the tier the journal has now."""
        self._book = book
        self._seen = book.journal.state().tier
        self._shown: Outcome | None = None
        self.tier_rose = False
        """Whether the last moment :meth:`rose` returned was the tier rising."""

    def reset(self) -> None:
        """Start again from the journal's tier now (a new day)."""
        self._seen = self._book.journal.state().tier

    def rose(self) -> tuple[JournalState, Outcome] | None:
        """After a change, return the journal's state and its reward if it's to be celebrated.

        That's its tier rising today (:attr:`tier_rose`), or a bullet breaking a record
        or reaching a milestone; each is returned once.
        """
        latest = self._book.journal.last_outcome
        if latest is None or latest[1] is self._shown:
            return None
        state, outcome = latest
        if state.day != self._book.today():
            return None
        seen, self._seen = self._seen, state.tier
        self.tier_rose = state.tier is not None and (seen is None or state.tier.rank > seen.rank)
        if self.tier_rose or outcome.new_records or outcome.milestones:
            self._shown = outcome
            return latest
        return None
