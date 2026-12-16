"""The phone's profiles and the open one, used through one lock.

:class:`OpenProfile` is the part of the companion that opens, makes and closes
profiles, and runs work on the open one. The screens and a sync run on
different threads, so every use of the open profile holds the lock
(:meth:`OpenProfile._with_book`); a change also asks for a sync
(:meth:`OpenProfile._change`).

Remember me (:mod:`numbergoup.remember`) opens the profile kept on this phone
without its password; the phone app gives it the Keystore
(:meth:`OpenProfile.use_device_keys`). The key store waits for the screen's
loop, so :meth:`OpenProfile.open_remembered`, :meth:`OpenProfile.unlock` and
:meth:`OpenProfile.forget_remembered`'s key removal run in the background.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import date, datetime
from typing import TYPE_CHECKING, TypeVar

from numbergoup.domain.errors import UserError
from numbergoup.domain.usage import OPENS
from numbergoup.profiles import Profile, ProfileStore
from numbergoup.remember import RememberMe
from numbergoup.service.book import Book
from numbergoup.storage.database import Database

if TYPE_CHECKING:
    from sealbox.device import DeviceKeys

    from numbergoup.domain.progress import Outcome

T = TypeVar("T")
COMPUTER_SETTING = "sync.computer"  # the last address a sync worked with (stays on this device)


class OpenProfile:
    """The companion's profiles and the open one: what its other parts build on."""

    store: ProfileStore
    remember: RememberMe  # the profile remembered on this phone (none can be, until keys)
    changed: Callable[[], None]  # after each change to the profile
    _clock: Callable[[], date]
    _now: Callable[[], datetime]
    _local_now: Callable[[], datetime]
    _lock: threading.RLock
    _book: Book | None
    _database: Database | None
    _profile: Profile | None
    _paired_at: dict[str, str]  # profile id -> where it was paired from
    _found: list[Outcome]  # secrets found by changes, waiting to be announced

    def profiles(self) -> list[Profile]:
        """Return the profiles on this phone."""
        return self.store.profiles()

    @property
    def profile(self) -> Profile | None:
        """Return the open profile, if any."""
        return self._profile

    def use_device_keys(self, keys: DeviceKeys | None) -> None:
        """Keep Remember me's key in ``keys`` (the phone's Keystore; ``None``: nowhere)."""
        self.remember = RememberMe(self.store, keys)

    def unlock(self, profile_id: str, password: str, *, remember: bool = False) -> None:
        """Open a profile with its password (closing any other); remember it if asked."""
        self._opened(profile_id, self.remember.unlock(profile_id, password, remember=remember))

    def open_remembered(self) -> bool:
        """Open the profile remembered on this phone; ``False`` if there isn't one.

        Raises:
            RememberedError: It couldn't be opened (see :meth:`RememberMe.open`).
        """
        database = self.remember.open()
        if database is None or database.profile_id is None:
            return False
        self._opened(database.profile_id, database)
        return True

    def forget_remembered(self) -> Callable[[], None]:
        """Turn Remember me off on this phone; return the key's removal, for the background."""
        return self.remember.forget_later()

    def _opened(self, profile_id: str, database: Database) -> None:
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
        self._book = Book(database, self._clock, self._now, self._local_now)
        self._book.usage.count(OPENS)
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
        """Run ``work`` as :meth:`_with_book` does, look for secrets, then ask for a sync."""
        result = self._with_book(work)
        self.discover()
        self.changed()
        return result

    def discover(self) -> None:
        """Look for secrets newly found; they wait for :meth:`take_found`."""
        with self._lock:
            found = self._book.secrets.discover() if self._book is not None else None
            if found is not None:
                self._found.append(found)

    def take_found(self) -> list[Outcome]:
        """Return the secrets found since last asked, to announce.

        Without the profile's lock, so a tap never waits for a sync (each pop is atomic).
        """
        found = []
        while self._found:
            found.append(self._found.pop(0))
        return found

    def _locked(self, work: Callable[[], T]) -> T:
        """Run ``work`` holding the lock (a sync's reads and writes of the profile)."""
        with self._lock:
            return work()
