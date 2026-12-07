"""The calendar's events."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.events import Event
from numbergoup.domain.text import now_text

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class EventStore:
    """The calendar's events."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    @staticmethod
    def _event_from_row(row: sqlite3.Row) -> Event:
        return Event(
            id=row["id"], day=date.fromisoformat(row["day"]), time=row["time"], title=row["title"]
        )

    def between(self, first: date, last: date) -> list[Event]:
        """Return the events from ``first`` to ``last`` (both included), in order."""
        rows = self._db.connection.execute(
            "SELECT * FROM events WHERE day BETWEEN ? AND ? ORDER BY day, time != '', time, id",
            (first.isoformat(), last.isoformat()),
        )
        return [self._event_from_row(row) for row in rows]

    def event(self, event_id: int) -> Event | None:
        """Return one event, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM events WHERE id = ?", (event_id,)
        ).fetchone()
        return None if row is None else self._event_from_row(row)

    def insert(self, day: date, time: str, title: str) -> Event:
        """Store a new event."""
        stamp = now_text()
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO events (day, time, title, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (day.isoformat(), time, title, stamp, stamp),
            )
        event = self.event(int(cursor.lastrowid or 0))
        assert event is not None
        return event

    def update(self, event_id: int, day: date, time: str, title: str) -> None:
        """Change an event."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE events SET day = ?, time = ?, title = ?, updated_at = ? WHERE id = ?",
                (day.isoformat(), time, title, now_text(), event_id),
            )

    def delete(self, event_id: int) -> None:
        """Remove an event."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM events WHERE id = ?", (event_id,))
