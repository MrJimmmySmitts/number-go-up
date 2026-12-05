"""The phone's profiles and the open one, used through one lock.

:class:`OpenProfile` is the part of the companion that opens, makes and closes
profiles, and runs work on the open one. The screens and a sync run on
different threads, so every use of the open profile holds the lock
(:meth:`OpenProfile._with_book`); a change also asks for a sync
(:meth:`OpenProfile._change`).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import date, datetime
from typing import TypeVar

from numbergoup.domain.errors import UserError
from numbergoup.profiles import Profile, ProfileStore
from numbergoup.service.book import Book
from numbergoup.storage.database import Database

T = TypeVar("T")
COMPUTER_SETTING = "sync.computer"  # the last address a sync worked with (stays on this device)


class OpenProfile:
    """The companion's profiles and the open one: what its other parts build on."""

    store: ProfileStore
    changed: Callable[[], None]  # after each change to the profile
    _clock: Callable[[], date]
    _now: Callable[[], datetime]
    _lock: threading.RLock
    _book: Book | None
    _database: Database | None
    _profile: Profile | None
    _paired_at: dict[str, str]  # profile id -> where it was paired from

    def profiles(self) -> list[Profile]:
        """Return the profiles on this phone."""
        return self.store.profiles()

    @property
    def profile(self) -> Profile | None:
        """Return the open profile, if any."""
        return self._profile

    def unlock(self, profile_id: str, password: str) -> None:
        """Open a profile with its password (closing any other)."""
        database = self.store.unlock(profile_id, password)
        with self._lock:
            book = self._open(profile_id, database)
            paired_at = self._paired_at.pop(profile_id, None)
            if paired_at is not None:
                book.set_setting(COMPUTER_SETTING, paired_at)

    def create(self, name: str, password: str) -> str:
        """Make a profile on this phone and open it; return its recovery key.

        The phone has no routine survey yet, so the profile starts with the
        starter tasks. The survey can be run on a computer once they're linked.
        """
        database, code = self.store.create(name, password)
        profile_id = database.profile_id
        assert profile_id is not None
        with self._lock:
            self._open(profile_id, database).routine.skip()
        return code

    def _open(self, profile_id: str, database: Database) -> Book:
        self._close()
        self._book = Book(database, self._clock, self._now)
        self._database = database
        self._profile = self.store.profile(profile_id)
        return self._book

    def lock(self) -> None:
        """Close the open profile."""
        with self._lock:
            self._close()

    def _close(self) -> None:
        if self._book is not None:
            self._book.close()
        self._book = None
        self._database = None
        self._profile = None

    def _with_book(self, work: Callable[[Book], T]) -> T:
        """Run ``work`` on the open profile, holding the lock; ``UserError`` if none is open."""
        with self._lock:
            if self._book is None:
                raise UserError("Unlock a profile first.")
            return work(self._book)

    def _change(self, work: Callable[[Book], T]) -> T:
        """Run ``work`` as :meth:`_with_book` does, then ask for a sync."""
        result = self._with_book(work)
        self.changed()
        return result

    def _locked(self, work: Callable[[], T]) -> T:
        """Run ``work`` holding the lock (a sync's reads and writes of the profile)."""
        with self._lock:
            return work()
