"""What Records' charts are drawn from: XP, tasks, writing and money, by day.

Read only, from the tables every other store keeps; nothing here is stored. Every query
is a constant; dates are parameters.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numbergoup.storage.database import Database

FIRST_DAYS = (
    "SELECT min(day) FROM logs",
    "SELECT min(entry_date) FROM journal_entries",
    "SELECT min(day) FROM budget_entries",
    "SELECT min(day) FROM budget_contributions",
)
"""The first day of each kind of thing charted (constants, never input)."""


class ChartRows:
    """Reads the rows Records' charts add up."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def first_day(self) -> date | None:
        """Return the first day anything charted happened, or ``None`` before anything has."""
        found = [
            row[0] for query in FIRST_DAYS for row in self._db.connection.execute(query) if row[0]
        ]
        return date.fromisoformat(min(found)) if found else None

    def keeps_money(self) -> bool:
        """Return whether the Coffers have ever had an entry or an amount saved."""
        connection = self._db.connection
        return any(
            connection.execute(query).fetchone() is not None
            for query in (
                "SELECT 1 FROM budget_entries LIMIT 1",
                "SELECT 1 FROM budget_contributions LIMIT 1",
            )
        )

    def awards(self, first: date, last: date) -> list[tuple[date, str, int]]:
        """Return ``(day, stat, XP)`` for each award from ``first`` to ``last``."""
        rows = self._db.connection.execute(
            "SELECT l.day, a.skill, a.amount FROM logs l JOIN awards a ON a.log_id = l.id"
            " WHERE l.day BETWEEN ? AND ?",
            (first.isoformat(), last.isoformat()),
        )
        return [(date.fromisoformat(row[0]), str(row[1]), int(row[2])) for row in rows]

    def logs(self, first: date, last: date) -> list[tuple[date, str]]:
        """Return ``(day, rarity)`` for each task done from ``first`` to ``last``."""
        rows = self._db.connection.execute(
            "SELECT l.day, t.rarity FROM logs l JOIN tasks t ON t.id = l.task_id"
            " WHERE l.day BETWEEN ? AND ?",
            (first.isoformat(), last.isoformat()),
        )
        return [(date.fromisoformat(row[0]), str(row[1])) for row in rows]

    def journal(self, first: date, last: date) -> list[tuple[date, str]]:
        """Return ``(day, text)`` for each journal entry from ``first`` to ``last``."""
        rows = self._db.connection.execute(
            "SELECT entry_date, text FROM journal_entries WHERE entry_date BETWEEN ? AND ?",
            (first.isoformat(), last.isoformat()),
        )
        return [(date.fromisoformat(row[0]), str(row[1])) for row in rows]

    def money(self, first: date, last: date) -> list[tuple[date, str, int]]:
        """Return ``(day, flow, cents)`` for each budget entry from ``first`` to ``last``."""
        rows = self._db.connection.execute(
            "SELECT day, flow, amount FROM budget_entries WHERE day BETWEEN ? AND ?",
            (first.isoformat(), last.isoformat()),
        )
        return [(date.fromisoformat(row[0]), str(row[1]), int(row[2])) for row in rows]

    def saved(self, last: date) -> list[tuple[date, str, int]]:
        """Return ``(day, goal, cents)`` for every amount put towards a goal up to ``last``."""
        rows = self._db.connection.execute(
            "SELECT day, goal, amount FROM budget_contributions WHERE day <= ?",
            (last.isoformat(),),
        )
        return [(date.fromisoformat(row[0]), str(row[1]), int(row[2])) for row in rows]
