"""Profiles: several people on one computer, each with a password and encrypted data.

Layout inside the data folder::

    profiles.json                 names and ids, so the picker can list them
    profiles/<id>/keys.json       the data key, sealed under password and recovery code
    profiles/<id>/numbergoup.ngu  the encrypted database
    profiles/<id>/backups/        encrypted daily backups
    profiles/<id>/open.lock       held while the profile is open, so it opens only once
    profiles/<id>/new-device      a copy from another device: give it its own id on first open
    profiles/<id>/linked-from     a copy a phone gave: note on first open that it has it all
    remember-me                   the profile Remember me opens (see numbergoup.remember)
    remembered/                   its key, sealed by Windows (DPAPI) to this account

Profile names are stored in plain text; everything else about a profile is
encrypted with its data key (see :mod:`sealbox.keys`, in :data:`numbergoup.sealing.FORMAT`).
"""

from __future__ import annotations

import contextlib
import json
import re
import secrets
import shutil
from dataclasses import dataclass
from pathlib import Path

from sealbox.keys import KeyFile, ScryptCost, data_context
from sealbox.seal import KEY_SIZE, DecryptionError, Sealer

from numbergoup.domain.clock import new_device_id
from numbergoup.domain.errors import UserError
from numbergoup.domain.text import clean_text, now_text
from numbergoup.sealing import FORMAT
from numbergoup.storage.database import Database
from numbergoup.storage.files import restrict_permissions, write_atomically
from numbergoup.storage.lock import ProfileLock
from numbergoup.storage.old_data import OldData, discard_copy, mark_imported, prepare_import
from numbergoup.sync import peers
from numbergoup.sync.pairing import LinkBundle

REGISTRY_NAME = "profiles.json"
REGISTRY_FORMAT = 1
PROFILES_FOLDER = "profiles"
KEY_FILE_NAME = "keys.json"
SEALED_DATABASE_NAME = "numbergoup.ngu"
LOCK_FILE_NAME = "open.lock"
NEW_DEVICE_MARKER = "new-device"
LINKED_FROM_MARKER = "linked-from"
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 1024
MAX_PROFILE_NAME_LENGTH = 40
_ID_PATTERN = re.compile(r"[0-9a-f]{16}")

IMPORTED_NOTICE = "Your existing data was moved into this profile and is now encrypted."


@dataclass(frozen=True)
class Profile:
    """One person's profile, as listed in the picker."""

    id: str
    name: str
    created_at: str


def is_profile_id(text: str) -> bool:
    """Return whether ``text`` has the shape of a profile id (16 hex digits)."""
    return bool(_ID_PATTERN.fullmatch(text))


def check_new_password(password: str) -> None:
    """Raise :class:`UserError` unless ``password`` is acceptable for a profile."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise UserError(f"Passwords need at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise UserError("That password is too long.")


class ProfileStore:
    """Creates, lists, unlocks and manages the profiles in a data folder."""

    def __init__(self, folder: Path, *, cost: ScryptCost | None = None) -> None:
        """Manage profiles under ``folder``; ``cost`` sets scrypt's work for new passwords."""
        self.folder = folder
        self._cost = cost or ScryptCost()

    # ----- listing -----

    def profiles(self) -> list[Profile]:
        """Return every profile, sorted by name."""
        path = self.folder / REGISTRY_NAME
        if not path.is_file():
            return []
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise UserError("The list of profiles is damaged.") from error
        found = []
        for item in raw.get("profiles", []) if isinstance(raw, dict) else []:
            with contextlib.suppress(KeyError, TypeError):
                profile = Profile(str(item["id"]), str(item["name"]), str(item["created_at"]))
                if _ID_PATTERN.fullmatch(profile.id):
                    found.append(profile)
        return sorted(found, key=lambda profile: profile.name.casefold())

    def profile(self, profile_id: str) -> Profile:
        """Return the profile with ``profile_id``."""
        for profile in self.profiles():
            if profile.id == profile_id:
                return profile
        raise UserError("That profile no longer exists.")

    # ----- creating and opening -----

    def create(
        self, name: str, password: str, *, import_from: OldData | None = None
    ) -> tuple[Database, str]:
        """Make a profile and open it. Returns the database and the recovery code.

        With ``import_from``, that data from before profiles becomes the profile's
        data. Once the encrypted copy is checked, the unencrypted copy in the data
        folder and its backups are deleted (Daybook's own files are left for the
        person to decide on: :func:`~numbergoup.storage.old_data.remove_daybook_files`),
        and Daybook's data is marked as brought in, so it isn't offered again.
        """
        name = clean_text(name, "Profile name", MAX_PROFILE_NAME_LENGTH)
        existing = self.profiles()
        if any(profile.name.casefold() == name.casefold() for profile in existing):
            raise UserError(f"There's already a profile called {name}.")
        check_new_password(password)
        profile = Profile(secrets.token_hex(8), name, now_text())
        folder = self._profile_folder(profile.id)
        folder.mkdir(parents=True)
        restrict_permissions(folder.parent)
        restrict_permissions(folder)
        try:
            keys, data_key, code = KeyFile.create(profile.id, password, self._cost, FORMAT)
            self._write_keys(keys)
            if import_from is not None:
                source = prepare_import(self.folder, import_from)
                try:
                    self._import(source, self._sealer(profile.id, data_key), folder)
                except BaseException:
                    if import_from.daybook:
                        discard_copy(source)  # Daybook's original is still there
                    raise
                mark_imported(self.folder, import_from)
            self._write_registry([*existing, profile])
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        database = self._open(profile.id, data_key)
        if import_from is not None:
            database.notice = IMPORTED_NOTICE
        return database, code

    def unlock(self, profile_id: str, password: str) -> Database:
        """Open a profile with its password."""
        return self._open(profile_id, self.data_key(profile_id, password))

    def open_with_key(self, profile_id: str, data_key: bytes) -> Database:
        """Open a profile with its data key (one remembered on this device).

        A key of the wrong size is refused; a wrong key fails as the database
        opens. Raises :class:`UserError` with the reason.
        """
        if not isinstance(data_key, bytes) or len(data_key) != KEY_SIZE:
            raise UserError("The remembered key isn't a key for this profile.")
        return self._open(profile_id, data_key)

    def recover(self, profile_id: str, code: str, new_password: str) -> Database:
        """Open a profile with its recovery code, setting a new password."""
        check_new_password(new_password)
        keys = self._read_keys(profile_id)
        try:
            data_key = keys.open_with_recovery(code)
        except ValueError as error:
            raise UserError(str(error)) from error
        except DecryptionError as error:
            raise UserError("That recovery key doesn't match this profile.") from error
        self._write_keys(keys.with_password(data_key, new_password))
        return self._open(profile_id, data_key)

    # ----- linking another device -----

    def link_bundle(
        self, profile_id: str, database: Database, *, sender_name: str = ""
    ) -> LinkBundle:
        """Return a copy of the open profile for another device (still password-sealed).

        With ``sender_name`` (a phone giving its profile to a computer), the copy
        also names this device, so the other one knows it has everything up to now.
        """
        keys = self._read_keys(profile_id)
        return LinkBundle(
            profile_id,
            self.profile(profile_id).name,
            keys.to_json(),
            database.sealed_copy(),
            device=new_device_id(),
            upto=database.latest_stamp(),
            sender=database.clock.device if sender_name else "",
            sender_name=sender_name,
        )

    def add_linked(self, bundle: LinkBundle) -> Profile:
        """Save a profile copied from another device. It opens with the same password.

        The copy gets its own device id (the one in the bundle, if any) the first
        time it's opened.
        """
        existing = self.profiles()
        if any(profile.id == bundle.profile_id for profile in existing):
            raise UserError("This profile is already on this device.")
        try:
            keys = KeyFile.from_json(bundle.keys_json, FORMAT)
        except ValueError as error:
            raise UserError(f"The copied profile can't be used: {error}") from error
        if keys.profile_id != bundle.profile_id:
            raise UserError("The copied profile's key file belongs to a different profile.")
        name = clean_text(bundle.name, "Profile name", MAX_PROFILE_NAME_LENGTH)
        taken = {profile.name.casefold() for profile in existing}
        number = 2
        while name.casefold() in taken:
            name = f"{bundle.name[: MAX_PROFILE_NAME_LENGTH - 5]} ({number})"
            number += 1
        profile = Profile(bundle.profile_id, name, now_text())
        folder = self._profile_folder(profile.id)
        folder.mkdir(parents=True)
        restrict_permissions(folder.parent)
        restrict_permissions(folder)
        try:
            self._write_keys(keys)
            write_atomically(folder / SEALED_DATABASE_NAME, bundle.sealed)
            (folder / NEW_DEVICE_MARKER).write_text(bundle.device, encoding="utf-8")
            if bundle.sender:
                linked_from = {"device": bundle.sender, "name": bundle.sender_name,
                               "upto": bundle.upto}  # fmt: skip
                (folder / LINKED_FROM_MARKER).write_text(json.dumps(linked_from), encoding="utf-8")
            self._write_registry([*existing, profile])
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return profile

    def change_password(self, profile_id: str, current: str, new: str) -> None:
        """Replace a profile's password."""
        check_new_password(new)
        data_key = self.data_key(profile_id, current)
        self._write_keys(self._read_keys(profile_id).with_password(data_key, new))

    def delete(self, profile_id: str, password: str) -> None:
        """Delete a profile and all its data, after checking its password."""
        self.data_key(profile_id, password)
        folder = self._profile_folder(profile_id)
        lock = ProfileLock(folder / LOCK_FILE_NAME)
        lock.release()
        self._write_registry([p for p in self.profiles() if p.id != profile_id])
        shutil.rmtree(folder, ignore_errors=True)

    # ----- internals -----

    def _profile_folder(self, profile_id: str) -> Path:
        if not _ID_PATTERN.fullmatch(profile_id):
            raise UserError("That profile no longer exists.")
        return self.folder / PROFILES_FOLDER / profile_id

    @staticmethod
    def _sealer(profile_id: str, data_key: bytes) -> Sealer:
        return Sealer(data_key, data_context(profile_id), FORMAT)

    def data_key(self, profile_id: str, password: str) -> bytes:
        """Return a profile's data key, checking its password (for Remember me)."""
        try:
            return self._read_keys(profile_id).open_with_password(password)
        except DecryptionError as error:
            raise UserError("That password isn't right.") from error

    def _read_keys(self, profile_id: str) -> KeyFile:
        path = self._profile_folder(profile_id) / KEY_FILE_NAME
        try:
            keys = KeyFile.from_json(path.read_text(encoding="utf-8"), FORMAT)
        except FileNotFoundError as error:
            raise UserError("That profile no longer exists.") from error
        except ValueError as error:
            raise UserError(f"This profile can't be opened: {error}") from error
        if keys.profile_id != profile_id:
            raise UserError("This profile's key file belongs to a different profile.")
        return keys

    def _write_keys(self, keys: KeyFile) -> None:
        path = self._profile_folder(keys.profile_id) / KEY_FILE_NAME
        write_atomically(path, keys.to_json().encode("utf-8"))

    def _write_registry(self, profiles: list[Profile]) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        restrict_permissions(self.folder)
        body = {
            "format": REGISTRY_FORMAT,
            "profiles": [
                {"id": p.id, "name": p.name, "created_at": p.created_at} for p in profiles
            ],
        }
        write_atomically(self.folder / REGISTRY_NAME, json.dumps(body, indent=2).encode("utf-8"))

    def _open(self, profile_id: str, data_key: bytes) -> Database:
        folder = self._profile_folder(profile_id)
        lock = ProfileLock(folder / LOCK_FILE_NAME)
        try:
            database = Database(
                folder / SEALED_DATABASE_NAME,
                sealer=self._sealer(profile_id, data_key),
                shared_folder=self.folder,
                on_close=lock.release,
            )
        except BaseException:
            lock.release()
            raise
        database.profile_id = profile_id
        marker = folder / NEW_DEVICE_MARKER
        if marker.exists():
            try:
                database.new_device(marker.read_text(encoding="utf-8").strip())
            except BaseException:
                database.close()
                raise
            marker.unlink()
        linked_from = folder / LINKED_FROM_MARKER
        if linked_from.exists():
            try:
                _note_sender(database, linked_from.read_text(encoding="utf-8"))
            except BaseException:
                database.close()
                raise
            linked_from.unlink()
        return database

    @staticmethod
    def _import(source: Path, sealer: Sealer, folder: Path) -> None:
        """Encrypt the database at ``source`` into ``folder``, then delete the plain copies."""
        plain = Database(source)  # brings older schemas up to date first
        try:
            data = plain.snapshot()
        finally:
            plain.close()
        target = folder / SEALED_DATABASE_NAME
        write_atomically(target, sealer.seal(data))
        if sealer.unseal(target.read_bytes()) != data:
            raise UserError("Your data couldn't be encrypted safely, so nothing was changed.")
        leftovers = [
            source.with_name(source.name + end) for end in ("", "-journal", "-wal", "-shm")
        ]
        leftovers += (source.parent / "backups").glob(f"{source.stem}-*.db")
        for path in leftovers:
            with contextlib.suppress(OSError):
                path.unlink()


def _note_sender(database: Database, text: str) -> None:
    """Record the phone that gave this copy as a linked device that has it all.

    A marker that can't be read is ignored: the phone's first sync then just
    sends a little more.
    """
    try:
        sender = json.loads(text)
        device, name, upto = sender["device"], sender["name"], sender["upto"]
    except (ValueError, KeyError, TypeError):
        return
    if not (isinstance(device, str) and isinstance(name, str) and isinstance(upto, str)):
        return
    with contextlib.suppress(ValueError), database.transaction() as connection:
        peers.record_sent(connection, device, name, upto)
