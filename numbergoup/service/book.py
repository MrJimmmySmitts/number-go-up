"""``Book``: builds every service for one database. It's what the UI is given."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from numbergoup.service.challenges import ChallengeService
from numbergoup.service.hub import Hub, Listener
from numbergoup.service.journal import JournalService
from numbergoup.service.notes import NoteService
from numbergoup.service.progress import ProgressService
from numbergoup.service.tasks import TaskService
from numbergoup.storage.database import Database


class Book:
    """One open profile's services. Every change is saved immediately.

    Each area has its own service: :attr:`journal`, :attr:`tasks`,
    :attr:`challenges`, :attr:`notes` and :attr:`progress`. What they share
    (today's date, change notifications and preferences) is here too.
    """

    def __init__(self, database: Database, clock: Callable[[], date] = date.today) -> None:
        """Work with ``database``; ``clock`` supplies today's date."""
        self._db = database
        self._hub = Hub(database, clock)
        self.progress = ProgressService(self._hub)
        self.journal = JournalService(self._hub, self.progress)
        self.tasks = TaskService(self._hub, self.progress)
        self.challenges = ChallengeService(self._hub, self.tasks)
        self.notes = NoteService(self._hub)

    @property
    def notice(self) -> str | None:
        """Return a message about how the database was opened, if any."""
        return self._db.notice

    @property
    def data_folder(self) -> Path:
        """Return the folder for files shared by every profile, such as sounds."""
        return self._db.shared_folder

    def today(self) -> date:
        """Return today's date."""
        return self._hub.today()

    def subscribe(self, listener: Listener) -> None:
        """Call ``listener`` with a topic (``service.hub.TOPIC_*``) after every change."""
        self._hub.subscribe(listener)

    def setting(self, key: str, default: Any) -> Any:
        """Return a stored preference, or ``default`` if it isn't set."""
        return self._hub.setting(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference. Listeners are not called."""
        self._hub.set_setting(key, value)

    def back_up(self) -> Path | None:
        """Make today's backup copy of the database if it hasn't been made yet."""
        return self._db.back_up(self.today())

    def close(self) -> None:
        """Close the database."""
        self._db.close()
