"""The secrets found, one row each, which syncs.

A row's uid is ``secret-<key>``, the same on every device, so a secret found on both
is one row (the newest stamp wins, and either day will do). Rows are never deleted:
a secret found stays found.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterable
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.text import now_text

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class SecretStore:
    """The secrets found."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def found(self) -> dict[str, date]:
        """Return each secret found, by key, with the day it was found."""
        found: dict[str, date] = {}
        for key, day in self._db.connection.execute("SELECT key, found_on FROM secrets"):
            with contextlib.suppress(TypeError, ValueError):  # (the table checks it's a date)
                found[str(key)] = date.fromisoformat(day)
        return found

    def add(self, keys: Iterable[str], day: date) -> None:
        """Keep ``keys`` as found on ``day`` (one transaction; ones already kept stay)."""
        stamp = now_text()
        with self._db.transaction() as connection:
            connection.executemany(
                "INSERT INTO secrets (key, found_on, created_at, updated_at, uid)"
                " SELECT ?, ?, ?, ?, ? WHERE NOT EXISTS"
                " (SELECT 1 FROM secrets WHERE uid = ? AND uid != '')",
                [
                    (key, day.isoformat(), stamp, stamp, f"secret-{key}", f"secret-{key}")
                    for key in keys
                ],
            )
