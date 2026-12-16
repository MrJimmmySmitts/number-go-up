"""Which tasks were done on which days, and the XP each earned."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from numbergoup.domain.skills import Skill
from numbergoup.domain.text import time_text

if TYPE_CHECKING:
    from collections.abc import Callable

    from numbergoup.storage.database import Database


class LogStore:
    """Which tasks were done on which days, and the XP each earned."""

    def __init__(self, database: Database, now: Callable[[], datetime] = datetime.now) -> None:
        """Work with ``database``; ``now`` supplies the local time a log is stamped with."""
        self._db = database
        self._now = now

    def log_days(self) -> dict[int, set[date]]:
        """Return, for each task, the days it was logged."""
        found: dict[int, set[date]] = {}
        for row in self._db.connection.execute("SELECT task_id, day FROM logs"):
            found.setdefault(row["task_id"], set()).add(date.fromisoformat(row["day"]))
        return found

    def set_log(self, task_id: int, day: date, awards: dict[Skill, int]) -> None:
        """Record a task as done on ``day`` with ``awards``, replacing any earlier log.

        Empty ``awards`` just removes the log.
        """
        with self._db.transaction() as connection:
            connection.execute(
                "DELETE FROM logs WHERE task_id = ? AND day = ?", (task_id, day.isoformat())
            )
            if not awards:
                return
            cursor = connection.execute(
                "INSERT INTO logs (task_id, day, logged_at) VALUES (?, ?, ?)",
                (task_id, day.isoformat(), time_text(self._now())),
            )
            connection.executemany(
                "INSERT INTO awards (log_id, skill, amount) VALUES (?, ?, ?)",
                [(cursor.lastrowid, skill.value, amount) for skill, amount in awards.items()],
            )

    def delete_log(self, task_id: int, day: date) -> bool:
        """Take back a log and its XP. Returns whether there was one."""
        with self._db.transaction() as connection:
            cursor = connection.execute(
                "DELETE FROM logs WHERE task_id = ? AND day = ?", (task_id, day.isoformat())
            )
        return cursor.rowcount > 0

    def logged_between(self, first: date, last: date) -> list[tuple[int, date]]:
        """Return ``(task id, day)`` for each log from ``first`` to ``last`` (both included)."""
        rows = self._db.connection.execute(
            "SELECT task_id, day FROM logs WHERE day BETWEEN ? AND ? ORDER BY logged_at, id",
            (first.isoformat(), last.isoformat()),
        )
        return [(int(row[0]), date.fromisoformat(row[1])) for row in rows]

    def logged_on(self, day: date) -> list[tuple[int, str, int]]:
        """Return ``(task id, logged at, XP)`` for each task logged on ``day``, earliest first."""
        rows = self._db.connection.execute(
            "SELECT l.task_id, l.logged_at, coalesce(sum(a.amount), 0) FROM logs l"
            " LEFT JOIN awards a ON a.log_id = l.id"
            " WHERE l.day = ? GROUP BY l.id ORDER BY l.logged_at, l.id",
            (day.isoformat(),),
        )
        return [(int(row[0]), str(row[1]), int(row[2])) for row in rows]

    def skill_xp(self) -> dict[Skill, int]:
        """Return the total XP earned in each skill."""
        totals = dict.fromkeys(Skill, 0)
        for row in self._db.connection.execute(
            "SELECT skill, sum(amount) AS total FROM awards GROUP BY skill"
        ):
            totals[Skill(row["skill"])] = int(row["total"])
        return totals

    def xp_by_day(self) -> dict[date, int]:
        """Return the XP earned on each day."""
        rows = self._db.connection.execute(
            "SELECT l.day, sum(a.amount) FROM logs l JOIN awards a ON a.log_id = l.id"
            " GROUP BY l.day"
        )
        return {date.fromisoformat(row[0]): int(row[1]) for row in rows}
