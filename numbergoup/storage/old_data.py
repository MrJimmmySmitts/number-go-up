"""Data from before profiles, brought into the first profile only when the person asks.

Two kinds: the unencrypted database (or JSON file) the app kept in its data folder
before profiles, and Daybook's database, where the app kept it under its earlier name.

- :func:`find_old_data` only looks: nothing is copied until the person says yes.
- :func:`prepare_import` makes the database the first profile takes over.
- :func:`mark_imported` notes that Daybook's data came in, so a later first profile
  (after every profile was deleted) doesn't bring it in again.
- :func:`remove_daybook_files` deletes Daybook's own unencrypted files once its data
  is safely in an encrypted profile, if the person agrees.
"""

from __future__ import annotations

import contextlib
import shutil
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from numbergoup.domain.constants import (
    DATABASE_NAME,
    LEGACY_DATABASE_NAME,
    LEGACY_FOLDER_NAME,
    LEGACY_JSON_NAME,
)
from numbergoup.domain.errors import UserError
from numbergoup.storage.database import Database
from numbergoup.storage.legacy import adopt_legacy_database, legacy_database_paths

IMPORTED_MARKER = "daybook-imported"
SQLITE_ENDS = ("", "-journal", "-wal", "-shm")
DAYBOOK_FILES = (
    *(LEGACY_DATABASE_NAME + end for end in SQLITE_ENDS),
    "daybook.sqlite3",
    LEGACY_JSON_NAME,
    LEGACY_JSON_NAME + ".imported",
)
"""The files Daybook kept: only these are ever deleted from its folder."""


@dataclass(frozen=True)
class OldData:
    """Data found from before profiles.

    Attributes:
        source: The database or JSON file found.
        daybook: Whether it's Daybook's, in Daybook's own folder (rather than this
            app's data folder).
    """

    source: Path
    daybook: bool

    @property
    def origin(self) -> str:
        """Where the data is from, for a sentence: "Daybook" or "the earlier version"."""
        return LEGACY_FOLDER_NAME if self.daybook else "the earlier version"


def find_old_data(folder: Path, legacy: Iterable[Path] | None = None) -> OldData | None:
    """Return data from before profiles that ``folder``'s first profile could take in.

    Looks in ``folder`` first, then for Daybook's database in ``legacy`` (by default
    where Daybook kept it), unless Daybook's data has been brought in before. Changes
    nothing.
    """
    for name in (DATABASE_NAME, LEGACY_JSON_NAME):
        if (folder / name).is_file():
            return OldData(folder / name, daybook=False)
    if (folder / IMPORTED_MARKER).exists():
        return None
    for candidate in legacy_database_paths() if legacy is None else legacy:
        if candidate.is_file():
            return OldData(candidate, daybook=True)
    return None


def prepare_import(folder: Path, old: OldData) -> Path:
    """Return the unencrypted database in ``folder`` for the first profile to take over.

    Daybook's database is copied (its original is left alone); a JSON file is read
    into a new database. Raises :class:`UserError` if the data can't be read, leaving
    no copy behind.
    """
    path = folder / DATABASE_NAME
    try:
        if old.daybook:
            adopt_legacy_database(path, [old.source])
        elif not path.exists():
            Database(path).close()  # creating it reads the JSON file beside it
    except (OSError, sqlite3.Error) as error:
        if old.daybook:
            discard_copy(path)
        raise UserError(f"Your data from {old.origin} couldn't be read.") from error
    return path


def discard_copy(path: Path) -> None:
    """Delete an unencrypted copy made by :func:`prepare_import`, and SQLite's side files."""
    for end in SQLITE_ENDS:
        with contextlib.suppress(OSError):
            path.with_name(path.name + end).unlink()


def mark_imported(folder: Path, old: OldData) -> None:
    """Note in ``folder`` that ``old`` was brought in, if it was Daybook's."""
    if old.daybook:
        (folder / IMPORTED_MARKER).write_text(str(old.source) + "\n", encoding="utf-8")


def remove_daybook_files(old: OldData) -> int:
    """Delete Daybook's own files beside ``old.source``; return how many went.

    Only Daybook's known files go (and its folder of generated sounds, if it holds
    nothing else), then the folder itself if that leaves it empty: anything else
    someone kept there stays.
    """
    folder = old.source.parent
    removed = 0
    for name in DAYBOOK_FILES:
        with contextlib.suppress(FileNotFoundError):
            (folder / name).unlink()
            removed += 1
    sounds = folder / "sounds"
    if sounds.is_dir() and all(p.suffix == ".wav" for p in sounds.iterdir()):
        shutil.rmtree(sounds, ignore_errors=True)
    with contextlib.suppress(OSError):
        folder.rmdir()  # only if empty
    return removed
