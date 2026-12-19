"""Changes: one synced row (or a delete) as plain data, and reading them from the database.

A :class:`Change` holds a row by its ``uid`` (never a local id) with the stamp of
its latest edit, so it means the same thing on every device. Its fields are
JSON-friendly, ready to be sent.

Kinds and their ``data``:

* ``task``, ``journal``, ``note``, ``ledger`` (a game's entry), ``event`` (on the
  calendar), ``day_note`` (a calendar day's bullet), ``budget_category``,
  ``budget_entry``, ``budget_goal``, ``budget_contribution``, ``quest`` and
  ``quest_step`` (naming its quest by uid) and ``usage`` (a device's day of counts of
  what's done in the app, named ``<device>@<day>``) and ``secret`` (one found, named
  ``secret-<key>``): the row's columns, as listed in :data:`ROW_FIELDS`;
* ``log``: ``task`` (the task's uid), ``day``, ``logged_at`` and ``awards``
  (skill name -> XP); awards travel with their log;
* ``setting``: ``value`` (JSON text); ``uid`` is the key. Only shared settings
  (:mod:`numbergoup.domain.settings`) are read or merged;
* ``deleted``: ``of`` (the kind deleted); ``stamp`` is when.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from numbergoup.domain.clock import Stamp
from numbergoup.domain.settings import is_shared

USAGE = "usage"
FOUND = "secret"  # a secret found (the kind's name, nothing to hide)

# Kind -> (table, the columns that travel). Local ids and foreign keys never do.
ROW_FIELDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "task": (
        "tasks",
        (
            "title",
            "rarity",
            "skills",
            "kind",
            "created_at",
            "archived",
            "category",
            "starred",
            "weekdays",
            "month_day",
            "month",
            "due_from",
        ),
    ),
    "journal": (
        "journal_entries",
        ("entry_date", "position", "text", "created_at", "updated_at", "level"),
    ),
    "note": ("notes", ("title", "body", "colour", "created_at", "updated_at")),
    "ledger": ("ledger", ("game", "action", "data", "at")),
    "event": ("events", ("day", "time", "title", "created_at", "updated_at")),
    "budget_category": (
        "budget_categories",
        ("name", "flow", "amount", "created_at", "updated_at"),
    ),
    "budget_entry": (
        "budget_entries",
        ("day", "category", "flow", "amount", "note", "created_at", "updated_at"),
    ),
    "day_note": ("day_notes", ("day", "position", "text", "created_at", "updated_at")),
    "budget_goal": ("budget_goals", ("name", "target", "due", "created_at", "updated_at")),
    "budget_contribution": (
        "budget_contributions",
        ("day", "goal", "amount", "created_at", "updated_at"),
    ),
    "quest": ("board_quests", ("title", "summary", "stages", "created_at", "updated_at")),
    "quest_step": (
        "quest_steps",
        (
            "quest",
            "stage",
            "position",
            "title",
            "details",
            "done",
            "gate",
            "notes",
            "critical",
            "created_at",
            "updated_at",
        ),
    ),
    USAGE: ("usage", ("device", "day", "counts", "created_at", "updated_at")),
    FOUND: ("secrets", ("key", "found_on", "created_at", "updated_at")),
}
ADDED_FIELDS: dict[str, frozenset[str]] = {
    "task": frozenset({"month_day", "month", "due_from"}),
    "quest_step": frozenset({"critical"}),
    "journal": frozenset({"level"}),
}
"""Fields added since devices began syncing, which an older device's changes leave out.

A change without one keeps what's stored (a new row gets the column's default).
"""
LOG = "log"
SETTING = "setting"
DELETED = "deleted"
KINDS = frozenset({*ROW_FIELDS, LOG, SETTING, DELETED})
DELETABLE = frozenset({*ROW_FIELDS, LOG})  # what a tombstone can be of


@dataclass(frozen=True)
class Change:
    """One row as it is now on the device that sends it, or its delete."""

    kind: str
    uid: str
    stamp: str
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return the change as plain JSON-friendly data."""
        return {"kind": self.kind, "uid": self.uid, "stamp": self.stamp, "data": self.data}

    @classmethod
    def from_dict(cls, raw: object) -> Change:
        """Read a change made by :meth:`as_dict`; raise ``ValueError`` if it isn't one."""
        fields = raw if isinstance(raw, dict) else {}
        kind, uid, stamp, data = (fields.get(key) for key in ("kind", "uid", "stamp", "data"))
        if (
            kind not in KINDS
            or not isinstance(uid, str)
            or not uid
            or not isinstance(stamp, str)
            or not isinstance(data, dict)
        ):
            raise ValueError("That isn't a change.")
        Stamp.parse(stamp)
        return cls(kind, uid, stamp, data)


def _rows(connection: sqlite3.Connection, since: str) -> list[Change]:
    found = []
    for kind, (table, columns) in ROW_FIELDS.items():
        # Table and column names are the constants above, never outside input.
        query = (
            f"SELECT uid, stamp, {', '.join(columns)} FROM {table} WHERE stamp > ? AND uid != ''"  # noqa: S608 - table and column names from ROW_FIELDS, never input  # nosec B608
        )
        for row in connection.execute(query, (since,)):
            data = {name: row[index + 2] for index, name in enumerate(columns)}
            found.append(Change(kind, row[0], row[1], data))
    return found


def _logs(connection: sqlite3.Connection, since: str) -> list[Change]:
    found = []
    rows = connection.execute(
        "SELECT l.id, l.uid, l.stamp, t.uid, l.day, l.logged_at FROM logs l"
        " JOIN tasks t ON t.id = l.task_id WHERE l.stamp > ? AND l.uid != ''",
        (since,),
    ).fetchall()
    for log_id, uid, stamp, task, day, logged_at in rows:
        awards = {
            str(skill): int(amount)
            for skill, amount in connection.execute(
                "SELECT skill, amount FROM awards WHERE log_id = ?", (log_id,)
            )
        }
        data = {"task": task, "day": day, "logged_at": logged_at, "awards": awards}
        found.append(Change(LOG, uid, stamp, data))
    return found


def _settings(connection: sqlite3.Connection, since: str) -> list[Change]:
    rows = connection.execute("SELECT key, value, stamp FROM settings WHERE stamp > ?", (since,))
    return [
        Change(SETTING, key, stamp, {"value": value})
        for key, value, stamp in rows
        if is_shared(key)
    ]


def _deletes(connection: sqlite3.Connection, since: str) -> list[Change]:
    rows = connection.execute("SELECT uid, kind, stamp FROM tombstones WHERE stamp > ?", (since,))
    return [Change(DELETED, uid, stamp, {"of": kind}) for uid, kind, stamp in rows]


def changes_since(connection: sqlite3.Connection, since: str = "") -> list[Change]:
    """Return every change stamped after ``since`` (all of them for ``''``), oldest first."""
    found = [
        *_rows(connection, since),
        *_logs(connection, since),
        *_settings(connection, since),
        *_deletes(connection, since),
    ]
    return sorted(found, key=lambda change: change.stamp)


def changes_for(connection: sqlite3.Connection, peer: str, since: str) -> tuple[list[Change], str]:
    """Return what to send ``peer`` since ``since``, and the newest stamp looked at.

    Rows whose latest stamp is the peer's own are left out: it made that
    version (or something newer) itself. The second value is what to record
    as sent once it confirms.
    """
    found = changes_since(connection, since)
    upto = max((change.stamp for change in found), default="")
    mine = [change for change in found if not change.stamp.endswith("-" + peer)]
    return mine, upto
