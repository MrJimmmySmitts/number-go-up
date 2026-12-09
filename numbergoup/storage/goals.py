"""Savings goals and the money put towards them."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.goals import Contribution, Goal
from numbergoup.domain.text import now_text

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


def _goal(row: sqlite3.Row) -> Goal:
    due = row["due"]
    return Goal(
        id=row["id"],
        name=row["name"],
        target=row["target"],
        due=date.fromisoformat(due) if due else None,
    )


def _contribution(row: sqlite3.Row) -> Contribution:
    return Contribution(
        id=row["id"], day=date.fromisoformat(row["day"]), goal=row["goal"], amount=row["amount"]
    )


class GoalStore:
    """Savings goals and their contributions."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    # ----- goals -----

    def goals(self) -> list[Goal]:
        """Return every goal, by name."""
        rows = self._db.connection.execute(
            "SELECT * FROM budget_goals ORDER BY name COLLATE NOCASE, id"
        )
        return [_goal(row) for row in rows]

    def goal(self, goal_id: int) -> Goal | None:
        """Return one goal, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM budget_goals WHERE id = ?", (goal_id,)
        ).fetchone()
        return None if row is None else _goal(row)

    def insert_goal(self, name: str, target: int, due: date | None) -> Goal:
        """Store a new goal."""
        stamp = now_text()
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO budget_goals (name, target, due, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (name, target, due.isoformat() if due else "", stamp, stamp),
            )
        goal = self.goal(int(cursor.lastrowid or 0))
        assert goal is not None
        return goal

    def update_goal(self, old: Goal, name: str, target: int, due: date | None) -> None:
        """Change a goal; its contributions take its new name."""
        stamp = now_text()
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE budget_goals SET name = ?, target = ?, due = ?, updated_at = ?"
                " WHERE id = ?",
                (name, target, due.isoformat() if due else "", stamp, old.id),
            )
            if name != old.name:
                connection.execute(
                    "UPDATE budget_contributions SET goal = ?, updated_at = ?"
                    " WHERE goal = ? COLLATE NOCASE",
                    (name, stamp, old.name),
                )

    def delete_goal(self, goal: Goal) -> None:
        """Remove a goal and the money put towards it."""
        with self._db.transaction() as connection:
            connection.execute(
                "DELETE FROM budget_contributions WHERE goal = ? COLLATE NOCASE", (goal.name,)
            )
            connection.execute("DELETE FROM budget_goals WHERE id = ?", (goal.id,))

    # ----- contributions -----

    def contributions(self) -> list[Contribution]:
        """Return every contribution, oldest first."""
        rows = self._db.connection.execute("SELECT * FROM budget_contributions ORDER BY day, id")
        return [_contribution(row) for row in rows]

    def set_aside_between(self, first: date, last: date) -> int:
        """Return what was put towards goals from ``first`` to ``last`` (both included)."""
        row = self._db.connection.execute(
            "SELECT coalesce(sum(amount), 0) FROM budget_contributions WHERE day BETWEEN ? AND ?",
            (first.isoformat(), last.isoformat()),
        ).fetchone()
        return int(row[0])

    def insert_contribution(self, day: date, goal: Goal, amount: int) -> Contribution:
        """Store money put towards ``goal`` on ``day``."""
        stamp = now_text()
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO budget_contributions (day, goal, amount, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (day.isoformat(), goal.name, amount, stamp, stamp),
            )
            row = connection.execute(
                "SELECT * FROM budget_contributions WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _contribution(row)
