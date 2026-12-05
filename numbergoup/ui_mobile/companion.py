"""The phone app's state and actions, with no toolkit: what its screens call.

A :class:`Companion` holds the phone's profiles and the one that's open. Its
screens and a sync can run on different threads, so every use of the open
profile goes through one lock. Syncing finds the computer on the Wi-Fi (a UDP
broadcast), falling back to the last address that worked.

A profile can come from the computer (:meth:`Companion.pair`) or be made here
(:meth:`Companion.create`); one made here can later be given to a computer
(:meth:`Companion.give`), and then syncs with it like any other.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import TypeVar

from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.games.arcade.scores import Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import utc_now
from numbergoup.games.shed.shed import Act, Shed
from numbergoup.profiles import Profile, ProfileStore
from numbergoup.service.arcade import Finished, variant_setting
from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.sound import MAX_VOLUME, clamp_volume
from numbergoup.storage.database import Database
from numbergoup.sync.channel import ProtocolError
from numbergoup.sync.client import UnreachableError, give_to, pair_with, sync_with
from numbergoup.sync.discovery import BROADCAST, DISCOVERY_PORT, find, find_pairing, find_taker
from numbergoup.sync.handshake import RefusedError
from numbergoup.sync.pairing import Invite, normalise_code
from numbergoup.sync.server import DEFAULT_PORT
from numbergoup.sync.session import GuardedReplica, SyncResult
from numbergoup.ui_mobile.tavern import Tavern, tavern_of
from numbergoup.ui_mobile.today import Today, records_of, today_of
from numbergoup.vault import ScryptCost

T = TypeVar("T")
COMPUTER_SETTING = "sync.computer"  # the last address a sync worked with (stays on this device)
SOUND_SETTING = "sound"  # as on the desktop
VOLUME_SETTING = "sound.volume"
_ADDRESS = re.compile(r"\s*([0-9A-Za-z.\-]+)\s*(?::\s*(\d{1,5}))?\s*")
NOT_FOUND = (
    "Couldn't find the computer. Open Number Go Up there with this profile, and check both"
    " are on the same Wi-Fi."
)
UNREACHABLE = (
    "Couldn't reach the computer at {host}. Open Number Go Up there with this profile (the"
    " app with Link a phone), and check both are on the same Wi-Fi."
)
NOT_PAIRING = (
    "Couldn't find a computer showing a code. On the computer, choose Link a phone, then try"
    " again (or type its address)."
)
NOT_TAKING = (
    "Couldn't find a computer showing a code. On the computer, choose Add a profile from a"
    " phone (on its list of profiles), then try again (or type its address)."
)


def parse_address(text: str) -> tuple[str, int | None]:
    """Read ``host`` or ``host:port`` as typed; ``UserError`` if it isn't one."""
    match = _ADDRESS.fullmatch(text)
    port = int(match.group(2)) if match and match.group(2) else None
    if match is None or (port is not None and not 0 < port < 65536):
        raise UserError("Type the computer's address as shown there, like 192.168.1.20.")
    return match.group(1), port


class Companion:
    """The phone's profiles, the open one, and pairing and syncing it."""

    def __init__(
        self,
        folder: Path,
        *,
        name: str = "Phone",
        cost: ScryptCost | None = None,
        clock: Callable[[], date] = date.today,
        now: Callable[[], datetime] = utc_now,
        targets: tuple[str, ...] = (BROADCAST,),
        find_port: int = DISCOVERY_PORT,
        find_seconds: float = 2.0,
    ) -> None:
        """Keep profiles in ``folder``; ``name`` is what computers call this phone.

        ``clock`` and ``now`` supply the date and time (UTC). ``targets``,
        ``find_port`` and ``find_seconds`` say how to look for the computer
        (tests use localhost).
        """
        self.store = ProfileStore(folder, cost=cost)
        self.name = name
        self._clock = clock
        self._now = now
        self._targets = targets
        self._find_port = find_port
        self._find_seconds = find_seconds
        self._lock = threading.RLock()
        self._book: Book | None = None
        self._database: Database | None = None
        self._profile: Profile | None = None
        self._paired_at: dict[str, str] = {}  # profile id -> where it was paired from
        self.changed: Callable[[], None] = lambda: None  # after each change to the profile

    # ----- profiles -----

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
        with self._lock:
            if self._book is None:
                raise UserError("Unlock a profile first.")
            return work(self._book)

    # ----- pairing -----

    def pair(self, code: str, address: str = "") -> Profile:
        """Copy a profile from the computer showing ``code``; it opens with the same password.

        Without ``address`` the computer is found on the Wi-Fi.
        """
        try:
            clean = normalise_code(code)
        except ValueError as error:
            raise UserError(str(error)) from error
        targets = self._targets
        if address.strip():
            host, _port = parse_address(address)
            targets = (host,)
        found = find_pairing(targets=targets, port=self._find_port, timeout=self._find_seconds)
        if found is None:
            raise UserError(NOT_PAIRING)
        host, port, profile_id = found
        try:
            bundle = pair_with(Invite(host, port, profile_id, clean), self.name)
        except RefusedError as error:
            raise UserError(str(error)) from error
        except ProtocolError as error:
            raise UserError(
                f"Pairing didn't work: {error} Check the code; each one works only once."
            ) from error
        profile = self.store.add_linked(bundle)
        self._paired_at[profile.id] = f"{host}:{port}"
        return profile

    def give(self, code: str, address: str = "") -> str:
        """Give the computer showing ``code`` a copy of the open profile; return its name.

        It opens there with the same password, and the two sync from then on.
        Without ``address`` the computer is found on the Wi-Fi.
        """
        try:
            clean = normalise_code(code)
        except ValueError as error:
            raise UserError(str(error)) from error
        targets = self._targets
        if address.strip():
            host, _port = parse_address(address)
            targets = (host,)
        with self._lock:
            if self._database is None or self._profile is None:
                raise UserError("Unlock a profile first.")
            bundle = self.store.link_bundle(
                self._profile.id, self._database, sender_name=self.name
            )
        found = find_taker(targets=targets, port=self._find_port, timeout=self._find_seconds)
        if found is None:
            raise UserError(NOT_TAKING)
        host, port, _name = found
        try:
            computer = give_to(host, port, clean, bundle, self.name)
        except RefusedError as error:
            raise UserError(str(error)) from error
        except UnreachableError as error:
            raise UserError(UNREACHABLE.format(host=error.host)) from error
        except ProtocolError as error:
            raise UserError(
                f"Adding the profile didn't work: {error} Check the code; each one works only"
                " once."
            ) from error

        def remember(book: Book) -> None:
            # The computer has everything up to here, so the first sync starts from it.
            book.record_sent(bundle.device, computer.name, bundle.upto)
            book.set_setting(COMPUTER_SETTING, f"{host}:{DEFAULT_PORT}")

        self._with_book(remember)
        return computer.name or "the computer"

    # ----- syncing -----

    def sync(self) -> SyncResult:
        """Sync the open profile with the computer."""
        with self._lock:
            if self._book is None or self._profile is None:
                raise UserError("Unlock a profile first.")
            profile_id = self._profile.id
            replica = GuardedReplica(BookReplica(self._book, profile_id, self.name), self._locked)
            remembered = self._book.setting(COMPUTER_SETTING, "")
        found = find(profile_id, targets=self._targets, port=self._find_port,
                     timeout=self._find_seconds)  # fmt: skip
        if found is None and isinstance(remembered, str) and remembered:
            host, port = parse_address(remembered)
            found = (host, port) if port is not None else None
        if found is None:
            raise UserError(NOT_FOUND)
        host, port = found
        try:
            result = sync_with(host, port, replica)
        except RefusedError as error:
            raise UserError(str(error)) from error
        except UnreachableError as error:
            raise UserError(UNREACHABLE.format(host=error.host)) from error
        except ProtocolError as error:
            raise UserError(f"Sync didn't finish: {error}") from error
        self._with_book(lambda book: book.set_setting(COMPUTER_SETTING, f"{host}:{port}"))
        return result

    def _locked(self, work: Callable[[], T]) -> T:
        with self._lock:
            return work()

    # ----- the screens -----

    def sound_settings(self) -> tuple[bool, int]:
        """Return whether sound is on for the open profile, and its volume (0 to 100)."""
        return self._with_book(
            lambda book: (
                bool(book.setting(SOUND_SETTING, True)),
                clamp_volume(book.setting(VOLUME_SETTING, MAX_VOLUME)),
            )
        )

    def set_sound(self, on: bool) -> None:
        """Turn sound on or off for the open profile."""
        self._change(lambda book: book.set_setting(SOUND_SETTING, on))

    def today(self) -> Today:
        """Return what the Today screen shows."""
        return self._with_book(today_of)

    def records(self) -> list[tuple[str, str]]:
        """Return what the Records screen shows."""
        return self._with_book(records_of)

    def complete(self, task_id: int) -> Outcome:
        """Log a task done today."""
        return self._change(lambda book: book.tasks.log(task_id))

    def undo(self, task_id: int) -> None:
        """Take back today's completion of a task."""
        self._change(lambda book: book.tasks.undo_log(task_id))

    def quick_add(self, title: str) -> None:
        """Add a common task, guessing its skills; it joins today's list."""
        skills = suggest_skills(title) or (DEFAULT_SKILL,)
        self._change(lambda book: book.tasks.add(title, Rarity.COMMON, skills))

    def add_journal(self, text: str) -> None:
        """Add a bullet to today's journal."""
        self._change(lambda book: book.journal.add(book.today(), text, self._last_bullet(book)))

    # ----- the Tavern -----

    def tavern(self) -> Tavern:
        """Return what the Tavern screen shows."""
        return self._with_book(tavern_of)

    def collect(self) -> int:
        """Collect the Taproom's takings; return the coin."""
        return self._change(lambda book: book.taproom.collect())

    # ----- the games -----

    def scores(self) -> Scores:
        """Return the games' records (from every device that's synced)."""
        return self._with_book(lambda book: book.arcade.scores())

    def variant(self, cabinet: Cabinet, keys: list[str]) -> str:
        """Return the variant last picked for ``cabinet``: one of ``keys``, at first the first."""
        if not keys:
            return ""
        stored = self._with_book(lambda book: book.setting(variant_setting(cabinet), keys[0]))
        return stored if stored in keys else keys[0]

    def set_variant(self, cabinet: Cabinet, variant: str) -> None:
        """Remember ``variant`` as the one picked for ``cabinet`` (on this phone)."""
        self._with_book(lambda book: book.set_setting(variant_setting(cabinet), variant))

    def finish_game(
        self, cabinet: Cabinet, score: int, variant: str, seconds: float, *, won: bool
    ) -> Finished:
        """Note a finished game; return it with the records before it."""
        return self._change(
            lambda book: book.arcade.finish(cabinet, score, variant, seconds, won=won)
        )

    def shed(self) -> Shed:
        """Return the Garden Shed as it is now."""
        return self._with_book(lambda book: book.shed.state())

    def tend(self, act: Act) -> None:
        """Do ``act`` in the Garden Shed now.

        Raises:
            UserError: if it can't be done now (saying why).
        """
        self._change(lambda book: book.shed.act(act))

    def _change(self, work: Callable[[Book], T]) -> T:
        result = self._with_book(work)
        self.changed()
        return result

    @staticmethod
    def _last_bullet(book: Book) -> int | None:
        entries = book.journal.entries_on(book.today())
        return entries[-1].id if entries else None
