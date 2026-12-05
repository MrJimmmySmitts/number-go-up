"""The phone and a computer: pairing, giving a profile made here, and syncing.

:class:`Linking` is the part of the companion that talks to the computer. It
finds the computer on the Wi-Fi (a UDP broadcast) or at an address typed in,
and syncing falls back to the last address that worked. Whatever goes wrong
comes back as a :class:`~numbergoup.domain.errors.UserError` saying what to do.
"""

from __future__ import annotations

import re

from numbergoup.domain.errors import UserError
from numbergoup.profiles import Profile
from numbergoup.service.book import Book
from numbergoup.service.replica import BookReplica
from numbergoup.sync.channel import ProtocolError
from numbergoup.sync.client import UnreachableError, give_to, pair_with, sync_with
from numbergoup.sync.discovery import find, find_pairing, find_taker
from numbergoup.sync.handshake import RefusedError
from numbergoup.sync.pairing import Invite, normalise_code
from numbergoup.sync.server import DEFAULT_PORT
from numbergoup.sync.session import GuardedReplica, SyncResult
from numbergoup.ui_mobile.companion_parts.open_profile import COMPUTER_SETTING, OpenProfile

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


def _clean_code(code: str) -> str:
    """Return ``code`` as the computer shows it; ``UserError`` if it can't be one."""
    try:
        return normalise_code(code)
    except ValueError as error:
        raise UserError(str(error)) from error


class Linking(OpenProfile):
    """The companion's pairing, giving and syncing with a computer (a part of it)."""

    name: str  # what computers call this phone
    _targets: tuple[str, ...]  # where to look for the computer
    _find_port: int
    _find_seconds: float

    def _where(self, address: str) -> tuple[str, ...]:
        """Return where to look for the computer: at ``address`` if typed, else the usual."""
        if address.strip():
            host, _port = parse_address(address)
            return (host,)
        return self._targets

    def pair(self, code: str, address: str = "") -> Profile:
        """Copy a profile from the computer showing ``code``; it opens with the same password.

        Without ``address`` the computer is found on the Wi-Fi.
        """
        clean = _clean_code(code)
        targets = self._where(address)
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
        clean = _clean_code(code)
        targets = self._where(address)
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
