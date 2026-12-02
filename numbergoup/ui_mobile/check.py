"""The phone build check: proves the real core runs on this device.

It needs no toolkit, so the same checks run in the tests and on the phone.
Each step opens up more of the core:

1. Python and SQLite (the database is decrypted in memory with ``deserialize``);
2. encryption with ``cryptography`` (AES-256-GCM);
3. a profile: made the first time, unlocked after that, which times scrypt;
4. the data: the catalogue, logging a task, the character's level;
5. saving and reopening, to show the change was kept.

The check uses its own throwaway profile, never anyone's real one.
"""

from __future__ import annotations

import os
import platform
import sqlite3
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.vault import KEY_SIZE, ScryptCost, seal, unseal

CHECK_PROFILE = "Phone check"
CHECK_PASSWORD = "phone check only"  # noqa: S105 - the throwaway check profile's password
CHECK_TASK = "Do the dishes"
PHONE_STORAGE_VARIABLE = "FLET_APP_STORAGE_DATA"  # set by Flet in a built app
DATA_FOLDER_NAME = "NumberGoUp"


@dataclass(frozen=True)
class CheckResult:
    """How one step went."""

    name: str
    ok: bool
    detail: str
    seconds: float


def check_data_dir() -> Path:
    """Return the folder the check keeps its profile in.

    On the phone that's the app's private storage. Elsewhere it's a temporary
    folder, so running the check never touches the desktop app's profiles.
    """
    phone = os.environ.get(PHONE_STORAGE_VARIABLE)
    if phone:
        return Path(phone) / DATA_FOLDER_NAME
    return Path(tempfile.gettempdir()) / "numbergoup-phone-check"


class _Run:
    """What the steps share: the profile store and the open database."""

    def __init__(self, folder: Path, cost: ScryptCost | None) -> None:
        self.store = ProfileStore(folder, cost=cost)
        self.database: Database | None = None

    def profile_id(self) -> str | None:
        for profile in self.store.profiles():
            if profile.name == CHECK_PROFILE:
                return profile.id
        return None

    def close(self) -> None:
        database, self.database = self.database, None
        if database is not None:
            database.close()


def _python(_run: _Run) -> str:
    if not hasattr(sqlite3.Connection, "deserialize"):
        raise RuntimeError(f"SQLite {sqlite3.sqlite_version} can't open a database from memory.")
    return (
        f"Python {platform.python_version()} on {sys.platform} ({platform.machine()}),"
        f" SQLite {sqlite3.sqlite_version}"
    )


def _encryption(_run: _Run) -> str:
    key = os.urandom(KEY_SIZE)
    message = b"number go up"
    if unseal(key, seal(key, message, b"check"), b"check") != message:
        raise RuntimeError("Decrypting didn't give back what was encrypted.")
    return f"AES-256-GCM with cryptography {metadata.version('cryptography')}"


def _profile(run: _Run) -> str:
    profile_id = run.profile_id()
    if profile_id is None:
        run.database, _code = run.store.create(CHECK_PROFILE, CHECK_PASSWORD)
        return "Made the check profile (scrypt and the first save)"
    run.database = run.store.unlock(profile_id, CHECK_PASSWORD)
    return "Unlocked the check profile (scrypt and decrypting)"


def _data(run: _Run) -> str:
    assert run.database is not None
    book = Book(run.database)
    task = book.tasks.find(CHECK_TASK)[0].task
    if all(done.task.id != task.id for done in book.tasks.completed_today()):
        book.tasks.log(task.id)
    level = book.progress.character().level
    device = run.database.clock.device
    count = book.tasks.catalogue_size()
    return f"{count} tasks, logged {CHECK_TASK!r}, level {level}, device {device}"


def _reopen(run: _Run) -> str:
    run.close()
    profile_id = run.profile_id()
    assert profile_id is not None
    run.database = run.store.unlock(profile_id, CHECK_PASSWORD)
    book = Book(run.database)
    if all(done.task.title != CHECK_TASK for done in book.tasks.completed_today()):
        raise RuntimeError("Today's log was lost when the profile was saved and reopened.")
    files = len(list(run.store.folder.rglob("*")))
    return f"Saved, reopened and found today's log ({files} files in {run.store.folder})"


STEPS: list[tuple[str, Callable[[_Run], str]]] = [
    ("Python and SQLite", _python),
    ("Encryption", _encryption),
    ("Profile", _profile),
    ("Tasks and XP", _data),
    ("Save and reopen", _reopen),
]


def run_checks(folder: Path, *, cost: ScryptCost | None = None) -> Iterator[CheckResult]:
    """Run each step in turn, yielding its result; stop after the first that fails."""
    run = _Run(folder, cost)
    try:
        for name, step in STEPS:
            started = time.perf_counter()
            try:
                detail, ok = step(run), True
            except Exception as error:  # noqa: BLE001 - every failure is the result
                detail, ok = f"{type(error).__name__}: {error}", False
            yield CheckResult(name, ok, detail, time.perf_counter() - started)
            if not ok:
                return
    finally:
        run.close()
