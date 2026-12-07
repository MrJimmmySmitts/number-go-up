"""The budget's categories and entries."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.budget import Category, Entry, Flow
from numbergoup.domain.text import now_text

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


def _category(row: sqlite3.Row) -> Category:
    return Category(id=row["id"], name=row["name"], flow=Flow(row["flow"]), amount=row["amount"])


def _entry(row: sqlite3.Row) -> Entry:
    return Entry(
        id=row["id"],
        day=date.fromisoformat(row["day"]),
        category=row["category"],
        flow=Flow(row["flow"]),
        amount=row["amount"],
        note=row["note"],
    )


class BudgetStore:
    """The budget's categories (the plan) and entries (money in and out)."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    # ----- categories -----

    def categories(self) -> list[Category]:
        """Return every category, by name."""
        rows = self._db.connection.execute(
            "SELECT * FROM budget_categories ORDER BY name COLLATE NOCASE, id"
        )
        return [_category(row) for row in rows]

    def category(self, category_id: int) -> Category | None:
        """Return one category, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM budget_categories WHERE id = ?", (category_id,)
        ).fetchone()
        return None if row is None else _category(row)

    def insert_category(self, name: str, flow: Flow, amount: int) -> Category:
        """Store a new category."""
        stamp = now_text()
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO budget_categories (name, flow, amount, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (name, flow.value, amount, stamp, stamp),
            )
        category = self.category(int(cursor.lastrowid or 0))
        assert category is not None
        return category

    def update_category(self, old: Category, name: str, flow: Flow, amount: int) -> None:
        """Change a category; its entries, in every month, take its new name and flow."""
        stamp = now_text()
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE budget_categories SET name = ?, flow = ?, amount = ?, updated_at = ?"
                " WHERE id = ?",
                (name, flow.value, amount, stamp, old.id),
            )
            if (name, flow) != (old.name, old.flow):
                connection.execute(
                    "UPDATE budget_entries SET category = ?, flow = ?, updated_at = ?"
                    " WHERE category = ? COLLATE NOCASE AND flow = ?",
                    (name, flow.value, stamp, old.name, old.flow.value),
                )

    def delete_category(self, category_id: int) -> None:
        """Remove a category (its entries stay, unplanned)."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM budget_categories WHERE id = ?", (category_id,))

    # ----- entries -----

    def entries_between(self, first: date, last: date) -> list[Entry]:
        """Return the entries from ``first`` to ``last`` (both included), oldest first."""
        rows = self._db.connection.execute(
            "SELECT * FROM budget_entries WHERE day BETWEEN ? AND ? ORDER BY day, id",
            (first.isoformat(), last.isoformat()),
        )
        return [_entry(row) for row in rows]

    def entry(self, entry_id: int) -> Entry | None:
        """Return one entry, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM budget_entries WHERE id = ?", (entry_id,)
        ).fetchone()
        return None if row is None else _entry(row)

    def insert_entry(self, day: date, category: Category, amount: int, note: str) -> Entry:
        """Store money in or out on ``day`` under ``category``."""
        stamp = now_text()
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO budget_entries"
                " (day, category, flow, amount, note, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (day.isoformat(), category.name, category.flow.value, amount, note, stamp, stamp),
            )
        entry = self.entry(int(cursor.lastrowid or 0))
        assert entry is not None
        return entry

    def update_entry(self, changed: Entry) -> None:
        """Save an entry's new day, category, flow, amount and note."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE budget_entries SET day = ?, category = ?, flow = ?, amount = ?,"
                " note = ?, updated_at = ? WHERE id = ?",
                (
                    changed.day.isoformat(),
                    changed.category,
                    changed.flow.value,
                    changed.amount,
                    changed.note,
                    now_text(),
                    changed.id,
                ),
            )

    def delete_entry(self, entry_id: int) -> None:
        """Remove an entry."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM budget_entries WHERE id = ?", (entry_id,))
