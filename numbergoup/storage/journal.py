"""Journal bullets: reading, ordering and editing them."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from typing import TYPE_CHECKING

from numbergoup.domain.journal import JournalEntry
from numbergoup.domain.outline import tidy_levels
from numbergoup.domain.text import time_text

if TYPE_CHECKING:
    from collections.abc import Callable

    from numbergoup.storage.database import Database


class JournalStore:
    """Journal bullets: reading, ordering and editing them."""

    def __init__(self, database: Database, now: Callable[[], datetime] = datetime.now) -> None:
        """Work with ``database``; ``now`` supplies the local time bullets are stamped with."""
        self._db = database
        self._now = now

    @staticmethod
    def _journal_from_row(row: sqlite3.Row) -> JournalEntry:
        return JournalEntry(
            id=row["id"],
            day=date.fromisoformat(row["entry_date"]),
            text=row["text"],
            position=row["position"],
            updated=datetime.fromisoformat(row["updated_at"]),
            level=int(row["level"]),
        )

    def journal_on(self, day: date) -> list[JournalEntry]:
        """Return a day's bullets in order."""
        rows = self._db.connection.execute(
            "SELECT * FROM journal_entries WHERE entry_date = ? ORDER BY position, id",
            (day.isoformat(),),
        )
        return [self._journal_from_row(row) for row in rows]

    def journal_entry(self, entry_id: int) -> JournalEntry | None:
        """Return one bullet, or ``None`` if it doesn't exist."""
        row = self._db.connection.execute(
            "SELECT * FROM journal_entries WHERE id = ?", (entry_id,)
        ).fetchone()
        return None if row is None else self._journal_from_row(row)

    def journal_counts(self) -> dict[date, int]:
        """Return how many top bullets each day has (those under another don't count).

        Levels are counted as they're shown (:func:`~numbergoup.domain.outline.tidy_levels`),
        so a day's first bullet is at the top whatever level is stored for it.
        """
        rows = self._db.connection.execute(
            "SELECT entry_date, level FROM journal_entries ORDER BY entry_date, position, id"
        )
        levels: dict[str, list[int]] = {}
        for day, level in rows:
            levels.setdefault(day, []).append(int(level))
        return {
            date.fromisoformat(day): tidy_levels(found).count(0) for day, found in levels.items()
        }

    def position_after(self, day: date, position: float) -> float | None:
        """Return the position of the bullet following ``position`` on ``day``."""
        row = self._db.connection.execute(
            "SELECT min(position) FROM journal_entries WHERE entry_date = ? AND position > ?",
            (day.isoformat(), position),
        ).fetchone()
        return row[0]

    def first_position(self, day: date) -> float | None:
        """Return the position of the day's first bullet."""
        row = self._db.connection.execute(
            "SELECT min(position) FROM journal_entries WHERE entry_date = ?", (day.isoformat(),)
        ).fetchone()
        return row[0]

    def last_position(self, day: date) -> float | None:
        """Return the position of the day's last bullet."""
        row = self._db.connection.execute(
            "SELECT max(position) FROM journal_entries WHERE entry_date = ?", (day.isoformat(),)
        ).fetchone()
        return row[0]

    def insert_journal(
        self, day: date, text: str, position: float, level: int = 0
    ) -> JournalEntry:
        """Store a new bullet."""
        stamp = time_text(self._now())
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO journal_entries"
                " (entry_date, position, text, created_at, updated_at, level)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (day.isoformat(), position, text, stamp, stamp, level),
            )
        entry = self.journal_entry(int(cursor.lastrowid or 0))
        assert entry is not None
        return entry

    def update_journal(self, entry_id: int, text: str, level: int) -> None:
        """Change a bullet's text and level."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET text = ?, level = ?, updated_at = ? WHERE id = ?",
                (text, level, time_text(self._now()), entry_id),
            )

    def move_journal(self, entry_id: int, day: date, position: float, level: int) -> None:
        """File a bullet under another date, at ``level`` there."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET entry_date = ?, position = ?, level = ?,"
                " updated_at = ? WHERE id = ?",
                (day.isoformat(), position, level, time_text(self._now()), entry_id),
            )

    def delete_journal(self, entry_id: int) -> None:
        """Remove a bullet."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM journal_entries WHERE id = ?", (entry_id,))
