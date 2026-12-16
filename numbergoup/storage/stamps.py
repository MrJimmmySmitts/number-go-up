"""What makes two copies of a profile mergeable: uids, change stamps and tombstones.

Every synced row has a ``uid`` (the same on every device) and a ``stamp`` from
this device's :class:`~numbergoup.domain.clock.HybridClock`. Triggers keep them
up to date, so the stores need no changes:

* a local insert gets a uid (if it has none) and a stamp;
* a local update gets a new stamp;
* a delete leaves a tombstone, so it can reach the other device.

A row written *with* its uid and stamp (a merge from another device) is left
as it is. A log's uid is its task's uid and its day (``<task uid>@<day>``), so
the same task done on the same day matches on every device.

The triggers call ``ngu_uid()`` and ``ngu_stamp()``, which :func:`install`
registers on the connection. Opening the database without them (with another
SQLite tool) can read it, but can't change it.
"""

from __future__ import annotations

import sqlite3
import uuid

from numbergoup.catalogue import JOURNAL_TASK_UID, catalogue_uid
from numbergoup.domain.clock import DEVICE_ID_LENGTH, HybridClock, new_device_id
from numbergoup.storage.script import run_script

HEX = frozenset("0123456789abcdef")

# Tables whose rows sync one by one, and the kind their tombstones record.
SYNCED_TABLES = {
    "tasks": "task",
    "journal_entries": "journal",
    "logs": "log",
    "notes": "note",
    "ledger": "ledger",
    "events": "event",
    "budget_categories": "budget_category",
    "budget_entries": "budget_entry",
    "day_notes": "day_note",
    "budget_goals": "budget_goal",
    "budget_contributions": "budget_contribution",
    "board_quests": "quest",
    "quest_steps": "quest_step",
    "usage": "usage",
    "secrets": "secret",
}

SYNC_SCHEMA = """
CREATE TABLE IF NOT EXISTS device (
    one         INTEGER PRIMARY KEY CHECK (one = 1),   -- a single row
    id          TEXT    NOT NULL                       -- this device's id
);

CREATE TABLE IF NOT EXISTS tombstones (
    uid         TEXT    PRIMARY KEY,           -- the deleted row's uid
    kind        TEXT    NOT NULL,              -- task, journal, log, note, ledger, event, ...
    stamp       TEXT    NOT NULL               -- when it was deleted
);

CREATE TABLE IF NOT EXISTS peers (
    device      TEXT    PRIMARY KEY,           -- a linked device's id
    name        TEXT    NOT NULL,
    synced_to   TEXT    NOT NULL DEFAULT '',   -- it has our changes up to this stamp
    last_synced TEXT                           -- when we last synced with it
);
"""


def new_uid() -> str:
    """Return a new random uid."""
    return uuid.uuid4().hex


def add_columns(connection: sqlite3.Connection) -> None:
    """Add ``uid`` and ``stamp`` to the synced tables, and ``stamp`` to settings, if missing."""
    wanted = dict.fromkeys(SYNCED_TABLES, ("uid", "stamp")) | {"settings": ("stamp",)}
    for table, columns in wanted.items():
        have = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        for column in columns:
            if column not in have:
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN {column} TEXT NOT NULL DEFAULT ''"
                )
    for table in SYNCED_TABLES:
        connection.execute(
            f"CREATE UNIQUE INDEX IF NOT EXISTS {table}_by_uid ON {table} (uid) WHERE uid != ''"
        )


def _triggers() -> str:
    parts = []
    for table, kind in SYNCED_TABLES.items():
        if table == "logs":
            # Stays '' if the task has no uid yet; assign_ids() fills it in then.
            uid = (
                "coalesce(nullif((SELECT t.uid FROM tasks t WHERE t.id = NEW.task_id), '')"
                " || '@' || NEW.day, '')"
            )
            forget = "DELETE FROM tombstones WHERE uid = (SELECT uid FROM logs WHERE id = NEW.id);"
        else:
            uid, forget = "ngu_uid()", ""
        # Table names and kinds are the constants above, never outside input.
        parts.append(f"""
CREATE TRIGGER IF NOT EXISTS {table}_stamp_insert AFTER INSERT ON {table}
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE {table}
    SET uid = CASE NEW.uid WHEN '' THEN {uid} ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    {forget}
END;
CREATE TRIGGER IF NOT EXISTS {table}_stamp_update AFTER UPDATE ON {table}
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE {table} SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER IF NOT EXISTS {table}_tombstone AFTER DELETE ON {table}
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, '{kind}', ngu_stamp());
END;""")  # noqa: S608 - table names from SYNCED_TABLES, never input  # nosec B608
    parts.append("""
CREATE TRIGGER IF NOT EXISTS settings_stamp_insert AFTER INSERT ON settings
WHEN NEW.stamp = ''
BEGIN
    UPDATE settings SET stamp = ngu_stamp() WHERE key = NEW.key;
END;
CREATE TRIGGER IF NOT EXISTS settings_stamp_update AFTER UPDATE ON settings
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE settings SET stamp = ngu_stamp() WHERE key = NEW.key;
END;""")
    return "\n".join(parts)


TRIGGERS = _triggers()


def device_id(connection: sqlite3.Connection) -> str:
    """Return this device's id, making one the first time."""
    row = connection.execute("SELECT id FROM device WHERE one = 1").fetchone()
    if row is not None:
        return str(row[0])
    made = new_device_id()
    connection.execute("INSERT INTO device (one, id) VALUES (1, ?)", (made,))  # in prepare's
    return made


def latest_stamp(connection: sqlite3.Connection) -> str:
    """Return the largest stamp stored anywhere (``''`` if none)."""
    tables = [*SYNCED_TABLES, "settings", "tombstones"]
    query = " UNION ALL ".join(f"SELECT max(stamp) FROM {table}" for table in tables)  # noqa: S608 - table names from SYNCED_TABLES, never input  # nosec B608
    return max((row[0] or "" for row in connection.execute(query)), default="")


def _start_clock(connection: sqlite3.Connection, device: str) -> HybridClock:
    """Make the clock for ``device``, after every stored stamp, and stamp with it."""
    clock = HybridClock(device)
    clock.observe(latest_stamp(connection))
    connection.create_function("ngu_stamp", 0, clock.next)
    return clock


def install(connection: sqlite3.Connection) -> HybridClock:
    """Set up stamping on ``connection`` (after :func:`add_columns`); return its clock.

    The clock starts after every stamp already stored, so stamps keep
    increasing even if this computer's clock has gone back.
    """
    run_script(connection, SYNC_SCHEMA)
    connection.create_function("ngu_uid", 0, new_uid)
    clock = _start_clock(connection, device_id(connection))
    run_script(connection, TRIGGERS)
    return clock


def replace_device(connection: sqlite3.Connection, device: str = "") -> HybridClock:
    """Give this copy a new device id (``device``, or a random one); return its clock."""
    if device and (len(device) != DEVICE_ID_LENGTH or not all(c in HEX for c in device)):
        raise ValueError("That isn't a device id.")
    made = device or new_device_id()
    with connection:
        connection.execute("UPDATE device SET id = ? WHERE one = 1", (made,))
    return _start_clock(connection, made)


def assign_ids(connection: sqlite3.Connection) -> None:
    """Give rows from before schema v7 their uids and stamps (inside a transaction).

    Built-in tasks get their fixed uid (the first live one, if a title is there
    twice), the journal task its own, and every other row a random one. Logs
    are then named after their task, and the triggers stamp every changed row.
    """
    taken = {row[0] for row in connection.execute("SELECT uid FROM tasks WHERE uid != ''")}
    rows = connection.execute(
        "SELECT id, title, kind FROM tasks WHERE uid = '' ORDER BY archived, id"
    ).fetchall()
    for task_id, title, kind in rows:
        fixed = JOURNAL_TASK_UID if kind == "journal" else catalogue_uid(title)
        uid = fixed if fixed is not None and fixed not in taken else new_uid()
        taken.add(uid)
        connection.execute("UPDATE tasks SET uid = ? WHERE id = ?", (uid, task_id))
    for table in (
        "journal_entries",
        "notes",
        "events",
        "budget_categories",
        "budget_entries",
        "day_notes",
        "budget_goals",
        "budget_contributions",
        "board_quests",
        "quest_steps",
    ):
        connection.execute(f"UPDATE {table} SET uid = ngu_uid() WHERE uid = ''")  # noqa: S608 - table names from SYNCED_TABLES, never input  # nosec B608
    connection.execute(
        "UPDATE logs SET uid = (SELECT t.uid FROM tasks t WHERE t.id = logs.task_id) || '@' || day"
    )
    connection.execute("UPDATE settings SET stamp = ngu_stamp() WHERE stamp = ''")
