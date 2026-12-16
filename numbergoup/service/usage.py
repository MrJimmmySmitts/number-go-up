"""Counting what's done in the app: kept in memory as it happens, saved now and then.

A click or a key is counted many times a minute, so counts wait in memory and are
saved together (:meth:`UsageService.save`): the UI saves on a timer and on closing,
and the book before a sync (perhaps on the sync's thread, hence the lock). A count that
takes a total past a mark (:func:`~numbergoup.domain.milestones.count_milestone`) is a
milestone to celebrate.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from datetime import date

from numbergoup.domain.milestones import count_milestone
from numbergoup.domain.progress import Outcome
from numbergoup.domain.settings import COUNTING
from numbergoup.domain.usage import COUNTERS, LEAST_MARK, added
from numbergoup.service.hub import TOPIC_COUNTING, Hub
from numbergoup.storage.usage import UsageStore


class UsageService:
    """Counts what's done in the app, and says when a total reaches a milestone."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s database and clock."""
        self._hub = hub
        self._store = UsageStore(hub.database)
        self._saved = self._store.totals()  # every device's saved totals
        self._waiting: defaultdict[date, dict[str, int]] = defaultdict(dict)
        self._lock = threading.Lock()

    def totals(self) -> dict[str, int]:
        """Return each counter's total: what's saved, on every device, and what's waiting."""
        with self._lock:
            found = dict(self._saved)
            for counts in self._waiting.values():
                found = added(found, counts)
            return found

    def days(self) -> dict[date, dict[str, int]]:
        """Return each day's counts, saved and waiting, every device's added together."""
        with self._lock:
            found = self._store.days()
            for day, counts in self._waiting.items():
                found[day] = added(found.get(day, {}), counts)
            return found

    @property
    def counting(self) -> bool:
        """Return whether what's done in the app is counted (on unless turned off)."""
        return bool(self._hub.setting(COUNTING, True))

    def set_counting(self, on: bool) -> None:
        """Count what's done in the app, or stop (for the profile, on every linked device).

        Stopping keeps what's been counted: nothing new is counted until it's on again.
        """
        self.save()
        self._hub.set_setting(COUNTING, bool(on))
        self._hub.notify(TOPIC_COUNTING)

    def count(self, counter: str, amount: int = 1) -> Outcome | None:
        """Count ``amount`` more of ``counter`` today; return the milestone it reached, if any.

        It never touches the database, so it's safe from any thread, even while a sync
        is writing (the phone counts taps on its screen's loop).
        """
        if counter not in COUNTERS or amount <= 0 or not self.counting:
            return None
        with self._lock:
            waiting = self._waiting[self._hub.today()]
            before = sum(counts.get(counter, 0) for counts in self._waiting.values())
            before += self._saved.get(counter, 0)
            waiting[counter] = waiting.get(counter, 0) + amount
        reached = count_milestone(
            COUNTERS[counter], before, before + amount, LEAST_MARK.get(counter, 0)
        )
        return None if reached is None else Outcome(0, 0, 0, None, [], milestones=(reached,))

    def save(self) -> None:
        """Save what's waiting (in one transaction)."""
        with self._lock:
            if not self._waiting:
                return
            self._store.add(self._waiting)
            saved = self._saved
            for counts in self._waiting.values():
                saved = added(saved, counts)
            self._saved, self._waiting = saved, defaultdict(dict)

    def reload(self) -> None:
        """Read the saved totals again (after another device's rows came in)."""
        totals = self._store.totals()
        with self._lock:
            self._saved = totals
