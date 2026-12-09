"""The calendar's day notes."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.day_notes import DayNote
from numbergoup.domain.text import now_text

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class DayNoteStore:
    """The calendar's day notes."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    @staticmethod
    def _note_from_row(row: sqlite3.Row) -> DayNote:
        return DayNote(
            id=row["id"],
            day=date.fromisoformat(row["day"]),
            text=row["text"],
            position=row["position"],
        )

    def between(self, first: date, last: date) -> list[DayNote]:
        """Return the notes from ``first`` to ``last`` (both included), each day's in order."""
        rows = self._db.connection.execute(
            "SELECT * FROM day_notes WHERE day BETWEEN ? AND ? ORDER BY day, position, id",
            (first.isoformat(), last.isoformat()),
        )
        return [self._note_from_row(row) for row in rows]

    def note(self, note_id: int) -> DayNote | None:
        """Return one note, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM day_notes WHERE id = ?", (note_id,)
        ).fetchone()
        return None if row is None else self._note_from_row(row)

    def last_position(self, day: date) -> float | None:
        """Return the position of ``day``'s last note (``None`` if it has none)."""
        row = self._db.connection.execute(
            "SELECT max(position) FROM day_notes WHERE day = ?", (day.isoformat(),)
        ).fetchone()
        return None if row[0] is None else float(row[0])

    def insert(self, day: date, text: str, position: float) -> DayNote:
        """Store a new note."""
        stamp = now_text()
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO day_notes (day, position, text, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (day.isoformat(), position, text, stamp, stamp),
            )
        note = self.note(int(cursor.lastrowid or 0))
        assert note is not None
        return note

    def update(self, note_id: int, text: str) -> None:
        """Change what a note says."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE day_notes SET text = ?, updated_at = ? WHERE id = ?",
                (text, now_text(), note_id),
            )

    def delete(self, note_id: int) -> None:
        """Remove a note."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM day_notes WHERE id = ?", (note_id,))
