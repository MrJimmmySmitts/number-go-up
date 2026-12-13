"""Tasks in the catalogue, including the automatic journal task."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import TYPE_CHECKING

from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.domain.skills import Skill, skills_from_text, skills_to_text
from numbergoup.domain.tasks import Task, TaskKind
from numbergoup.domain.text import now_text
from numbergoup.storage.schema import ensure_journal_task

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class TaskStore:
    """Tasks in the catalogue, including the automatic journal task."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    @staticmethod
    def _task_from_row(row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            title=row["title"],
            rarity=Rarity(row["rarity"]),
            skills=skills_from_text(row["skills"]),
            kind=TaskKind(row["kind"]),
            category=Category.parse(row["category"]),
            starred=bool(row["starred"]),
            weekdays=int(row["weekdays"]) & EVERY_DAY,
        )

    def tasks(self) -> list[Task]:
        """Return every task that hasn't been deleted, oldest first."""
        rows = self._db.connection.execute("SELECT * FROM tasks WHERE archived = 0 ORDER BY id")
        return [self._task_from_row(row) for row in rows]

    def all_tasks(self) -> dict[int, Task]:
        """Return every task ever made, deleted ones included."""
        rows = self._db.connection.execute("SELECT * FROM tasks")
        return {row["id"]: self._task_from_row(row) for row in rows}

    def created_days(self) -> dict[int, date]:
        """Return the day each task was made, by id (a damaged date is left out)."""
        made: dict[int, date] = {}
        for row in self._db.connection.execute("SELECT id, created_at FROM tasks"):
            try:
                made[row["id"]] = date.fromisoformat(str(row["created_at"])[:10])
            except ValueError:
                continue
        return made

    def task(self, task_id: int) -> Task | None:
        """Return one live task, or ``None``."""
        row = self._db.connection.execute(
            "SELECT * FROM tasks WHERE id = ? AND archived = 0", (task_id,)
        ).fetchone()
        return None if row is None else self._task_from_row(row)

    def journal_task(self) -> Task:
        """Return the automatic journal task."""
        row = self._db.connection.execute(
            "SELECT * FROM tasks WHERE kind = 'journal' LIMIT 1"
        ).fetchone()
        if row is None:
            with self._db.transaction() as connection:
                ensure_journal_task(connection)
            row = self._db.connection.execute(
                "SELECT * FROM tasks WHERE kind = 'journal' LIMIT 1"
            ).fetchone()
        return self._task_from_row(row)

    def insert_task(
        self,
        title: str,
        rarity: Rarity,
        skills: tuple[Skill, ...],
        category: Category,
        starred: bool,
        *,
        weekdays: int = 0,
        uid: str = "",
        created_at: str = "",
    ) -> Task:
        """Store a new task (with ``uid``, or a random one), made at ``created_at`` or now."""
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks"
                " (uid, title, rarity, skills, created_at, category, starred, weekdays)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    uid,
                    title,
                    rarity.value,
                    skills_to_text(skills),
                    created_at or now_text(),
                    category.value,
                    int(starred),
                    weekdays & EVERY_DAY,
                ),
            )
        task = self.task(int(cursor.lastrowid or 0))
        assert task is not None
        return task

    def save_task(self, task: Task) -> None:
        """Write a changed task back."""
        with self._db.transaction() as connection:
            connection.execute(
                "UPDATE tasks SET title = ?, rarity = ?, skills = ?, category = ?, starred = ?,"
                " weekdays = ? WHERE id = ?",
                (
                    task.title,
                    task.rarity.value,
                    skills_to_text(task.skills),
                    task.category.value,
                    int(task.starred),
                    task.weekdays & EVERY_DAY,
                    task.id,
                ),
            )

    def deleted_task_id(self, uid: str) -> int | None:
        """Return the id of the deleted task with ``uid``, if there is one."""
        row = self._db.connection.execute(
            "SELECT id FROM tasks WHERE uid = ? AND archived = 1", (uid,)
        ).fetchone()
        return None if row is None else int(row["id"])

    def restore_task(self, task_id: int) -> None:
        """Bring back a deleted task, with the XP and history it had."""
        with self._db.transaction() as connection:
            connection.execute("UPDATE tasks SET archived = 0 WHERE id = ?", (task_id,))

    def archive_all_but(self, keep_id: int) -> int:
        """Hide every task but ``keep_id`` (the journal's), keeping their XP; return how many."""
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "UPDATE tasks SET archived = 1 WHERE archived = 0 AND id != ?", (keep_id,)
            )
        return cursor.rowcount

    def archive_task(self, task_id: int) -> None:
        """Hide a task while keeping the XP it earned."""
        with self._db.transaction() as connection:
            connection.execute("UPDATE tasks SET archived = 1 WHERE id = ?", (task_id,))
