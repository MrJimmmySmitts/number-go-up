"""What Records' Numbers are counted from: your own writing, when tasks were done, the totals.

Read only, from the tables every other store keeps; nothing here is stored.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numbergoup.storage.database import Database

WRITING = (
    "SELECT entry_date, text FROM journal_entries",
    "SELECT day, text FROM day_notes",
    "SELECT NULL, notes FROM quest_steps WHERE notes != ''",
    "SELECT day, note FROM budget_entries WHERE note != ''",
)
"""Where your own words are, each as (day or none, text); the notes are read apart."""

MARKS = (
    "SELECT count(*), max(updated_at), sum(length(text)) FROM journal_entries",
    "SELECT count(*), max(updated_at), sum(length(text)) FROM day_notes",
    "SELECT count(*), max(updated_at), sum(length(notes)) FROM quest_steps",
    "SELECT count(*), max(updated_at), sum(length(note)) FROM budget_entries",
    "SELECT count(*), max(updated_at), sum(length(title) + length(body)) FROM notes",
)
"""What changes when the writing does: how many, the last change, how long (constants)."""

COUNTS = {
    "journal": "SELECT count(*) FROM journal_entries",
    "notes": "SELECT count(*) FROM notes",
    "day_notes": "SELECT count(*) FROM day_notes",
    "events": "SELECT count(*) FROM events",
    "money": "SELECT count(*) FROM budget_entries",
    "steps": "SELECT count(*) FROM quest_steps WHERE done != ''",
    "days": (
        "SELECT count(*) FROM (SELECT day FROM logs UNION SELECT entry_date FROM journal_entries)"
    ),
}
"""How each total is counted (constants, never input)."""


class TallyStore:
    """Reads what Records' Numbers are counted from."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def writing(self) -> list[tuple[date | None, str]]:
        """Return each bit of your own writing, with the day it's filed under (if it has one)."""
        found: list[tuple[date | None, str]] = []
        connection = self._db.connection
        for query in WRITING:
            for day, text in connection.execute(query):
                found.append((date.fromisoformat(day) if day else None, str(text)))
        for title, body in connection.execute("SELECT title, body FROM notes"):
            try:
                bullets = [str(item) for item in json.loads(body)]
            except (ValueError, TypeError):
                bullets = []
            found.append((None, "\n".join([str(title), *bullets])))
        return found

    def writing_mark(self) -> tuple[object, ...]:
        """Return a mark of the writing that changes whenever any of it does (cheap to read)."""
        connection = self._db.connection
        return tuple(tuple(connection.execute(query).fetchone()) for query in MARKS)

    def _times(self, query: str) -> list[datetime]:
        times = []
        for (text,) in self._db.connection.execute(query):
            try:
                times.append(datetime.fromisoformat(str(text)).replace(tzinfo=None))
            except ValueError:
                continue
        return times

    def logged_times(self) -> list[datetime]:
        """Return when each task was logged (each device's own clock; unreadable ones left out)."""
        return self._times("SELECT logged_at FROM logs")

    def journal_times(self) -> list[datetime]:
        """Return when each journal bullet was written (as :meth:`logged_times` does)."""
        return self._times("SELECT created_at FROM journal_entries")

    def done_mark(self) -> tuple[object, ...]:
        """Return a mark of the tasks done and the usage counts, that changes when they do."""
        connection = self._db.connection
        return (
            tuple(connection.execute("SELECT count(*), max(stamp) FROM logs").fetchone()),
            tuple(connection.execute("SELECT count(*), max(stamp) FROM usage").fetchone()),
        )

    def counts(self) -> dict[str, int]:
        """Return the totals named in :data:`COUNTS`."""
        connection = self._db.connection
        return {name: int(connection.execute(sql).fetchone()[0]) for name, sql in COUNTS.items()}
