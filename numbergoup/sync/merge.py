"""Merging another device's changes in: per row, the newest stamp wins.

Merging is idempotent and order-independent: the same changes merged twice, or
in any order, or split across several syncs, leave the same data. So a sync
that stops halfway can simply run again.

* A row (task, journal bullet, note, event, day note, budget category, entry or goal,
  money put towards a goal, quest or quest step, log, shared setting) is written if
  its stamp is newer than both this device's copy and any tombstone for it. It keeps
  its stamp, so it doesn't count as a new change here.
* A delete removes the row and keeps the sender's tombstone. Tasks are never
  deleted (their XP stays), so a task's delete archives it instead.
* A log needs its task: tasks are merged before everything else.
* A change that's malformed, or whose task this device doesn't have, is
  rejected; the rest still merge. So is a day's usage counts not named after
  their own device and day (one device's can't take another's place), or a
  secret found not named after its key.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any

from numbergoup.domain.settings import is_shared
from numbergoup.domain.skills import Skill
from numbergoup.sync.changes import (
    ADDED_FIELDS,
    DELETABLE,
    DELETED,
    FOUND,
    LOG,
    ROW_FIELDS,
    SETTING,
    USAGE,
    Change,
)
from numbergoup.sync.peers import rewind_others

if TYPE_CHECKING:
    from numbergoup.storage.database import Database

_SCALARS = (str, int, float)


@dataclass
class MergeResult:
    """What a merge did."""

    applied: int = 0
    rejected: int = 0  # malformed, or its task isn't here
    journal_days: set[date] = field(default_factory=set)  # days whose bullets changed
    earliest: str = ""  # the oldest stamp applied

    def note_applied(self, stamp: str) -> None:
        """Count one more change applied, stamped ``stamp``."""
        self.applied += 1
        self.earliest = min(self.earliest, stamp) if self.earliest else stamp


class _RejectedError(Exception):
    """This change can't be merged here."""


def _newer_here(connection: sqlite3.Connection, table: str, uid: str, stamp: str) -> bool:
    """Return whether this device has ``uid`` at ``stamp`` or newer (as a row or a tombstone)."""
    # "uid != ''" lets SQLite use the partial uid index. Table names come from
    # ROW_FIELDS and the fixed names below, never outside input.
    where = "key = ?" if table == "settings" else "uid = ? AND uid != ''"
    row = connection.execute(f"SELECT stamp FROM {table} WHERE {where}", (uid,)).fetchone()  # noqa: S608 - names from ROW_FIELDS by the change's kind, never its text  # nosec B608
    gone = connection.execute("SELECT stamp FROM tombstones WHERE uid = ?", (uid,)).fetchone()
    here = max(row[0] if row else "", gone[0] if gone else "")
    return here >= stamp


def _day(value: Any) -> date | None:
    with contextlib.suppress(TypeError, ValueError):
        return date.fromisoformat(value)
    return None


def _journal_day(connection: sqlite3.Connection, uid: str) -> date | None:
    row = connection.execute(
        "SELECT entry_date FROM journal_entries WHERE uid = ? AND uid != ''", (uid,)
    ).fetchone()
    return _day(row[0]) if row else None


def _apply_row(connection: sqlite3.Connection, change: Change, result: MergeResult) -> bool:
    table, columns = ROW_FIELDS[change.kind]
    if (
        change.kind == USAGE
        and change.uid != f"{change.data.get('device')}@{change.data.get('day')}"
    ):
        raise _RejectedError  # a device's counts are its own: named after it and their day
    if change.kind == FOUND and change.uid != f"secret-{change.data.get('key')}":
        raise _RejectedError  # one row a secret, on every device
    if _newer_here(connection, table, change.uid, change.stamp):
        return False
    added = ADDED_FIELDS.get(change.kind, frozenset())
    columns = tuple(name for name in columns if name in change.data or name not in added)
    values = [change.data.get(name) for name in columns]
    if not all(isinstance(value, _SCALARS) for value in values):
        raise _RejectedError
    if change.kind == "journal":
        result.journal_days.update(
            day
            for day in (_journal_day(connection, change.uid), _day(change.data["entry_date"]))
            if day is not None
        )
    exists = f"SELECT 1 FROM {table} WHERE uid = ? AND uid != ''"  # noqa: S608 - names from ROW_FIELDS by the change's kind, never its text  # nosec B608
    if connection.execute(exists, (change.uid,)).fetchone():
        assignments = ", ".join(f"{name} = ?" for name in columns)
        connection.execute(
            f"UPDATE {table} SET {assignments}, stamp = ? WHERE uid = ? AND uid != ''",  # noqa: S608 - names from ROW_FIELDS by the change's kind, never its text  # nosec B608
            (*values, change.stamp, change.uid),
        )
    else:
        names = ", ".join(columns)
        marks = ", ".join("?" for _ in columns)
        connection.execute(
            f"INSERT INTO {table} ({names}, uid, stamp) VALUES ({marks}, ?, ?)",  # noqa: S608 - names from ROW_FIELDS by the change's kind, never its text  # nosec B608
            (*values, change.uid, change.stamp),
        )
        connection.execute("DELETE FROM tombstones WHERE uid = ?", (change.uid,))
    return True


def _apply_log(connection: sqlite3.Connection, change: Change) -> bool:
    if _newer_here(connection, "logs", change.uid, change.stamp):
        return False
    data = change.data
    task = connection.execute(
        "SELECT id FROM tasks WHERE uid = ? AND uid != ''", (data.get("task"),)
    ).fetchone()
    day = _day(data.get("day"))
    awards = data.get("awards")
    if task is None or day is None or not isinstance(awards, dict):
        raise _RejectedError
    if change.uid != f"{data['task']}@{day.isoformat()}":
        raise _RejectedError
    parsed = [(Skill(skill).value, int(amount)) for skill, amount in awards.items()]
    connection.execute(
        "DELETE FROM logs WHERE uid = ? OR (task_id = ? AND day = ?)",
        (change.uid, task[0], day.isoformat()),
    )
    cursor = connection.execute(
        "INSERT INTO logs (task_id, day, logged_at, uid, stamp) VALUES (?, ?, ?, ?, ?)",
        (task[0], day.isoformat(), str(data.get("logged_at", "")), change.uid, change.stamp),
    )
    connection.executemany(
        "INSERT INTO awards (log_id, skill, amount) VALUES (?, ?, ?)",
        [(cursor.lastrowid, skill, amount) for skill, amount in parsed],
    )
    connection.execute("DELETE FROM tombstones WHERE uid = ?", (change.uid,))
    return True


def _apply_setting(connection: sqlite3.Connection, change: Change) -> bool:
    value = change.data.get("value")
    if not is_shared(change.uid) or not isinstance(value, str):
        raise _RejectedError
    if _newer_here(connection, "settings", change.uid, change.stamp):
        return False
    connection.execute(
        "INSERT INTO settings (key, value, stamp) VALUES (?, ?, ?) ON CONFLICT (key)"
        " DO UPDATE SET value = excluded.value, stamp = excluded.stamp",
        (change.uid, value, change.stamp),
    )
    return True


def _apply_delete(connection: sqlite3.Connection, change: Change, result: MergeResult) -> bool:
    kind = change.data.get("of")
    if kind not in DELETABLE:
        raise _RejectedError
    table = "logs" if kind == LOG else ROW_FIELDS[kind][0]
    if _newer_here(connection, table, change.uid, change.stamp):
        return False
    if kind == "task":
        connection.execute(
            "UPDATE tasks SET archived = 1, stamp = ? WHERE uid = ?", (change.stamp, change.uid)
        )
        return True
    if kind == "journal":
        day = _journal_day(connection, change.uid)
        if day is not None:
            result.journal_days.add(day)
    connection.execute(f"DELETE FROM {table} WHERE uid = ?", (change.uid,))  # noqa: S608 - names from ROW_FIELDS by the change's kind, never its text  # nosec B608
    connection.execute(
        "INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (?, ?, ?)",
        (change.uid, kind, change.stamp),
    )
    return True


def _apply(connection: sqlite3.Connection, change: Change, result: MergeResult) -> bool:
    if change.kind in ROW_FIELDS:
        return _apply_row(connection, change, result)
    if change.kind == LOG:
        return _apply_log(connection, change)
    if change.kind == SETTING:
        return _apply_setting(connection, change)
    if change.kind == DELETED:
        return _apply_delete(connection, change, result)
    raise _RejectedError


def _order(change: Change) -> tuple[int, str]:
    """Tasks (and their deletes) first, so logs find their task; then oldest first."""
    is_task = change.kind == "task" or (change.kind == DELETED and change.data.get("of") == "task")
    return (0 if is_task else 1, change.stamp)


def merge(
    database: Database, changes: Iterable[Change], *, source: str | None = None
) -> MergeResult:
    """Merge ``changes`` into ``database`` in one transaction, and return what happened.

    ``source`` is the device they came from: other linked devices are then
    rewound (see :func:`~numbergoup.sync.peers.rewind_others`) so they get them too.
    """
    result = MergeResult()
    ordered = sorted(changes, key=_order)
    with database.transaction() as connection:
        if not connection.in_transaction:
            connection.execute("BEGIN")  # else each savepoint would commit on its own
        for change in ordered:
            connection.execute("SAVEPOINT change")
            try:
                applied = _apply(connection, change, result)
            except (_RejectedError, KeyError, TypeError, ValueError, sqlite3.Error):
                connection.execute("ROLLBACK TO change")
                result.rejected += 1
            else:
                if applied:  # otherwise this device already had it, or something newer
                    result.note_applied(change.stamp)
            connection.execute("RELEASE change")
        if source is not None and result.earliest:
            rewind_others(connection, source, result.earliest)
    for change in ordered:
        database.clock.observe(change.stamp)
    return result
