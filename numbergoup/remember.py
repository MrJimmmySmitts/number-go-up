"""Remember me: open one profile on this device without typing its password.

When someone ticks Remember me as they unlock, the profile's data key (never the
password) is handed to the device's own secret store (:mod:`sealbox.device`:
Windows' DPAPI, the Secret Service on Linux, the Keychain on a Mac, the phone's own store),
which ties it to their account on this device. Next time the app starts, it opens
that profile straight away.

Only one profile is remembered on a device at a time. Which one is in the plain
file ``remember-me`` in the data folder (its id, which ``profiles.json`` lists
anyway); the key is only in the secret store. Neither is in the profile's
database, so neither syncs or travels in a copy given to another device.

Unticking it, locking the profile, or deleting it forgets the key. A key that
can't be used (damaged, from another account, the wrong size, or not this
profile's) is forgotten too, and the person unlocks with their password as
before, told why: :class:`RememberedError`.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable
from pathlib import Path

from sealbox.device import DeviceKeyError, DeviceKeys, device_keys
from sealbox.seal import DecryptionError

from numbergoup.domain.errors import UserError
from numbergoup.profiles import Profile, ProfileStore, is_profile_id
from numbergoup.storage.database import Database
from numbergoup.storage.files import write_atomically
from numbergoup.storage.lock import ProfileInUseError

MARKER_NAME = "remember-me"
"""The file in the data folder naming the remembered profile."""
KEYS_FOLDER = "remembered"
"""The folder in the data folder for the DPAPI-sealed keys (on Windows)."""
PURPOSE = "Number Go Up remember me"
"""Bound into each kept key, so no other app's or feature's secret opens here."""
_MAX_MARKER = 64


class RememberedError(UserError):
    """The remembered profile couldn't be opened; :attr:`profile` is the one to unlock."""

    def __init__(self, profile: Profile, message: str) -> None:
        """Say why ``profile`` didn't open by itself."""
        super().__init__(message)
        self.profile = profile


class RememberMe:
    """The device's remembered profile, if any, over a :class:`ProfileStore`."""

    def __init__(self, store: ProfileStore, keys: DeviceKeys | None) -> None:
        """Remember profiles of ``store`` in ``keys`` (``None``: this device can't)."""
        self.store = store
        self._keys = keys

    @property
    def available(self) -> bool:
        """Return whether this device can remember a profile (has a secret store)."""
        return self._keys is not None

    def profile(self) -> Profile | None:
        """Return the remembered profile, if there is one and it still exists."""
        profile_id = self._marked()
        if profile_id is None:
            return None
        try:
            return self.store.profile(profile_id)
        except UserError:
            self.forget()  # deleted, or never one of ours
            return None

    def is_remembered(self, profile_id: str) -> bool:
        """Return whether ``profile_id`` is the remembered profile."""
        return self.available and self._marked() == profile_id

    def unlock(self, profile_id: str, password: str, *, remember: bool) -> Database:
        """Open a profile with its password, remembering it (or forgetting it) as asked.

        If the device can't keep the key, the profile still opens, and its
        notice says Remember me is off.
        """
        data_key = self.store.data_key(profile_id, password)
        database = self.store.open_with_key(profile_id, data_key)
        if remember and self._keys is not None:
            try:
                self.forget()
                self._keys.save(profile_id, data_key)
                write_atomically(self._marker, profile_id.encode("ascii"))
            except (DeviceKeyError, ValueError, OSError) as error:
                self.forget()
                database.notice = f"Remember me couldn't be turned on: {error}"
        elif self.is_remembered(profile_id):
            self.forget()
        return database

    def open(self) -> Database | None:
        """Open the remembered profile; ``None`` if there isn't one.

        Raises:
            RememberedError: It couldn't be opened. Unless it's only open
                elsewhere, the key has been forgotten.
        """
        profile = self.profile() if self._keys is not None else None
        if profile is None or self._keys is None:
            return None
        try:
            return self.store.open_with_key(profile.id, self._load(profile.id))
        except ProfileInUseError as error:
            raise RememberedError(profile, str(error)) from error
        except (
            UserError,
            DecryptionError,
            DeviceKeyError,
            ValueError,
            OSError,
            sqlite3.Error,
        ) as error:
            self.forget()
            reason = str(error).rstrip(".") or "the key couldn't be used"
            raise RememberedError(
                profile, f"Remember me was turned off ({reason}). Unlock with your password."
            ) from error

    def _load(self, profile_id: str) -> bytes:
        """Return the kept key for ``profile_id``; ``UserError`` if it's gone."""
        data_key = self._keys.load(profile_id) if self._keys is not None else None
        if data_key is None:
            raise UserError("the key is no longer kept on this device")
        return data_key

    def forget(self, profile_id: str | None = None) -> None:
        """Forget the remembered profile (only if it's ``profile_id``, when given).

        Never fails: what can't be removed can't be used either, as the marker goes.
        """
        self.forget_later(profile_id)()

    def forget_later(self, profile_id: str | None = None) -> Callable[[], None]:
        """Turn Remember me off now; return the rest (removing the key) to run in the background.

        For the phone, whose key store waits for the screen's loop. Once this returns,
        nothing is remembered, even before the key is gone.
        """
        marked = self._marked()
        if marked is None or (profile_id is not None and marked != profile_id):
            return lambda: None
        with contextlib.suppress(OSError):
            self._marker.unlink(missing_ok=True)
        keys = self._keys

        def remove_key() -> None:
            if keys is not None:
                with contextlib.suppress(DeviceKeyError, ValueError, OSError):
                    keys.forget(marked)

        return remove_key

    @property
    def _marker(self) -> Path:
        return self.store.folder / MARKER_NAME

    def _marked(self) -> str | None:
        """Return the id in the marker, if it's a profile id (it's checked: hostile)."""
        try:
            with self._marker.open("rb") as file:
                raw = file.read(_MAX_MARKER + 1)
        except OSError:
            return None
        text = raw.decode("ascii", errors="replace").strip()
        if len(raw) > _MAX_MARKER or not is_profile_id(text):
            with contextlib.suppress(OSError):
                self._marker.unlink(missing_ok=True)
            return None
        return text


def remember_me(store: ProfileStore) -> RememberMe:
    """Return Remember me for a desktop's ``store``, with this device's secret store."""
    return RememberMe(store, device_keys(store.folder / KEYS_FOLDER, PURPOSE))
