"""Shared plumbing for the services: today's date, change notifications and preferences."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from numbergoup.storage.database import Database
from numbergoup.storage.settings import SettingsStore

Listener = Callable[[str], None]

TOPIC_TASKS = "tasks"
"""XP or the catalogue changed."""
TOPIC_JOURNAL = "journal"
"""Journal bullets were edited without affecting XP."""
TOPIC_JOURNAL_XP = "journal_xp"
"""The journal's bullet count (and so its XP) changed."""
TOPIC_NOTES = "notes"
"""Notes changed."""
TOPIC_EVENTS = "events"
"""Calendar events or day notes changed."""
TOPIC_BUDGET = "budget"
"""The budget's plan, entries or goals changed."""
TOPIC_ARCADE = "arcade"
"""A game was finished (best scores may have changed)."""
TOPIC_SHED = "shed"
"""Something was done in the Greenhouse."""
TOPIC_QUESTS = "quests"
"""A quest on the Quest Board, or one of its steps, changed."""
TOPIC_PRIZES = "prizes"
"""A game's prize box was earned or opened, a cosmetic bought, put on or taken off."""
TOPIC_LICENCE = "licence"
"""A licence key was entered or removed (what's unlocked may have changed)."""
TOPIC_SECRETS = "secrets"
"""A secret was found (Records' Secrets changed)."""
TOPIC_COUNTING = "counting"
"""Counting what's done in the app was turned on or off."""


class Hub:
    """What every service shares: the database, the clock, listeners and preferences."""

    def __init__(
        self,
        database: Database,
        clock: Callable[[], date],
        local_now: Callable[[], datetime] = datetime.now,
    ) -> None:
        """Work with ``database``; ``clock`` supplies today's date, ``local_now`` the local time.

        The local time stamps what's done (a task finished, a bullet written), which the
        secrets of the hour read: tests fix it, so they find the same at any hour.
        """
        self.database = database
        self._clock = clock
        self.local_now = local_now
        self._prefs = SettingsStore(database)
        self._settings = self._prefs.settings()
        self._listeners: list[Listener] = []

    def today(self) -> date:
        """Return today's date."""
        return self._clock()

    def subscribe(self, listener: Listener) -> None:
        """Call ``listener`` with a topic (one of the ``TOPIC_*`` names) after every change."""
        self._listeners.append(listener)

    def notify(self, topic: str) -> None:
        """Tell every listener that something about ``topic`` changed."""
        for listener in list(self._listeners):
            listener(topic)

    def setting(self, key: str, default: Any) -> Any:
        """Return a stored preference, or ``default`` if it isn't set."""
        return self._settings.get(key, default)

    def reload_settings(self) -> None:
        """Read preferences again, after a sync changed them underneath."""
        self._settings = self._prefs.settings()

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference. Listeners are not called."""
        if self._settings.get(key) != value:
            self._prefs.set_setting(key, value)
            self._settings[key] = value
