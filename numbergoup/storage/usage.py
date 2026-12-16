"""The counts of what's done in the app: one row a day for each device, which syncs.

A row's uid is its device's id and its day (``<device>@<day>``), so it's the same
row on every device and only the device that counted it changes it; the totals are
the sum of every device's rows (see :mod:`numbergoup.domain.usage`).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.text import now_text
from numbergoup.domain.usage import added, counts_text, read_counts
from numbergoup.storage.stamps import device_id

if TYPE_CHECKING:
    from collections.abc import Mapping

    from numbergoup.storage.database import Database


class UsageStore:
    """The usage counts, a row per device and day."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def totals(self) -> dict[str, int]:
        """Return every counter's total, from every device's rows."""
        found: dict[str, int] = {}
        for (counts,) in self._db.connection.execute("SELECT counts FROM usage"):
            found = added(found, read_counts(counts))
        return found

    def devices(self) -> int:
        """Return how many devices have counted what's done in the app."""
        return int(
            self._db.connection.execute("SELECT count(DISTINCT device) FROM usage").fetchone()[0]
        )

    def days(self) -> dict[date, dict[str, int]]:
        """Return each day's counts, every device's added together."""
        found: dict[date, dict[str, int]] = {}
        for day, counts in self._db.connection.execute("SELECT day, counts FROM usage"):
            when = date.fromisoformat(day)
            found[when] = added(found.get(when, {}), read_counts(counts))
        return found

    def add(self, counted: Mapping[date, Mapping[str, int]]) -> None:
        """Add ``counted`` (by day) to this device's rows, in one transaction."""
        with self._db.transaction() as connection:
            device = device_id(connection)
            for day, counts in counted.items():
                if not any(counts.values()):
                    continue
                uid = f"{device}@{day.isoformat()}"
                row = connection.execute(
                    "SELECT counts FROM usage WHERE uid = ? AND uid != ''", (uid,)
                ).fetchone()
                stamp = now_text()
                if row is None:
                    connection.execute(
                        "INSERT INTO usage (device, day, counts, created_at, updated_at, uid)"
                        " VALUES (?, ?, ?, ?, ?, ?)",
                        (device, day.isoformat(), counts_text(counts), stamp, stamp, uid),
                    )
                else:
                    connection.execute(
                        "UPDATE usage SET counts = ?, updated_at = ? WHERE uid = ?",
                        (counts_text(added(read_counts(row[0]), counts)), stamp, uid),
                    )
