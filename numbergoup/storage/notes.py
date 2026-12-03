"""Saved notes."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import TYPE_CHECKING

from numbergoup.domain.notes import Note, NoteColour

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class NoteStore:
    """Saved notes."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    @staticmethod
    def _note_from_row(row: sqlite3.Row) -> Note:
        try:
            bullets = tuple(str(item) for item in json.loads(row["body"]))
        except (ValueError, TypeError):
            bullets = ()
        return Note(
            id=row["id"],
            title=row["title"],
            bullets=bullets,
            colour=NoteColour(row["colour"]),
            created=datetime.fromisoformat(row["created_at"]),
            updated=datetime.fromisoformat(row["updated_at"]),
        )

    def notes(self) -> list[Note]:
        """Return every note, most recently changed first."""
        rows = self._db.connection.execute("SELECT * FROM notes ORDER BY updated_at DESC, id DESC")
        return [self._note_from_row(row) for row in rows]

    def note(self, note_id: int) -> Note | None:
        """Return one note, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
        return None if row is None else self._note_from_row(row)

    def insert_note(self, title: str, bullets: tuple[str, ...], colour: NoteColour) -> Note:
        """Store a new note."""
        stamp = datetime.now().isoformat(timespec="microseconds")
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO notes (title, body, colour, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (title, json.dumps(list(bullets)), colour.value, stamp, stamp),
            )
        note = self.note(int(cursor.lastrowid or 0))
        assert note is not None
        return note

    def update_note(
        self, note_id: int, title: str, bullets: tuple[str, ...], colour: NoteColour
    ) -> None:
        """Change a note."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE notes SET title = ?, body = ?, colour = ?, updated_at = ? WHERE id = ?",
                (
                    title,
                    json.dumps(list(bullets)),
                    colour.value,
                    datetime.now().isoformat(timespec="microseconds"),
                    note_id,
                ),
            )

    def delete_note(self, note_id: int) -> None:
        """Remove a note."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))
