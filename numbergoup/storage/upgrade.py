"""Bringing a database to the current schema: a new one, or one from any earlier version.

:func:`prepare` configures a connection and upgrades it in one transaction. The
schema itself is :mod:`~numbergoup.storage.schema`.
"""

from __future__ import annotations

import sqlite3

from numbergoup.catalogue import (
    CATALOGUE,
    JOURNAL_TASK_TITLE,
    JOURNAL_TASK_UID,
    catalogue_uid,
    guess_category,
)
from numbergoup.domain.clock import HybridClock
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.journal import JOURNAL_SKILLS, journal_tier
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.domain.skills import DEFAULT_SKILL, skills_to_text, suggest_skills
from numbergoup.domain.text import now_text
from numbergoup.storage.retag import admin_to_intelligence, retag_catalogue
from numbergoup.storage.schema import (
    DATED_COLUMNS,
    JOURNAL_LEVEL_COLUMN,
    SCHEMA,
    SCHEMA_VERSION,
)
from numbergoup.storage.script import run_script
from numbergoup.storage.stamps import add_columns, assign_ids, install


def prepare(connection: sqlite3.Connection) -> HybridClock:
    """Configure a fresh connection and bring its schema up to date.

    Returns the clock that stamps this connection's changes
    (see :mod:`~numbergoup.storage.stamps`).
    """
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA secure_delete = ON")
    connection.execute("PRAGMA busy_timeout = 3000")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise UserError(f"This database was made by a newer version of {APP_NAME}.")
    # One transaction for the lot: a new database is written once, and an upgrade
    # either happens completely or not at all.
    connection.execute("BEGIN")
    try:
        clock = _bring_up_to_date(connection, version)
        connection.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)}")
    except BaseException:
        connection.rollback()
        raise
    connection.commit()
    connection.execute("SELECT count(*) FROM tasks").fetchone()
    return clock


def _bring_up_to_date(connection: sqlite3.Connection, version: int) -> HybridClock:
    """Create what's missing and upgrade from schema ``version`` (inside a transaction)."""
    _add_old_columns(connection, version)
    run_script(connection, SCHEMA)
    add_columns(connection)
    clock = install(connection)
    if version < SCHEMA_VERSION:
        if version == 1:
            _upgrade_from_v1(connection)
        elif version == 2:
            _upgrade_from_v2(connection)
        if 1 <= version <= 3:
            connection.execute(
                "UPDATE tasks SET starred = 1 WHERE archived = 0 AND kind = 'normal'"
            )
        if 1 <= version < 4:
            categorise(connection)
            _fill_catalogue(connection)
        if version < 6:
            connection.execute("UPDATE notes SET colour = 'blue' WHERE colour = 'yellow'")
            connection.execute(
                "UPDATE tasks SET weekdays = ? WHERE title = ? AND weekdays = 0",
                (1 << WEEKDAY_NAMES.index("Thu"), "Sweep the floor"),
            )
        ensure_journal_task(connection)
        if version < 7:
            assign_ids(connection)
        if 1 <= version < 8:
            retag_catalogue(connection)
        if 1 <= version < 15:
            admin_to_intelligence(connection)
        if 14 <= version < 16:
            _mark_checkpoints(connection)
    return clock


def _add_old_columns(connection: sqlite3.Connection, version: int) -> None:
    """Before the schema runs: rename and add the columns earlier versions didn't have."""
    if version == 1:
        connection.execute("ALTER TABLE tasks RENAME TO tasks_v1")
    if version == 3:
        connection.execute("ALTER TABLE tasks ADD COLUMN category TEXT NOT NULL DEFAULT 'other'")
        connection.execute("ALTER TABLE tasks ADD COLUMN starred INTEGER NOT NULL DEFAULT 0")
    if 3 <= version <= 5:
        connection.execute(
            "ALTER TABLE tasks ADD COLUMN weekdays INTEGER NOT NULL DEFAULT 0"
            " CHECK (weekdays BETWEEN 0 AND 127)"
        )
    if 3 <= version < 18:
        have = {row[1] for row in connection.execute("PRAGMA table_info(tasks)")}
        for column in DATED_COLUMNS:
            if column.split()[0] not in have:  # names and types are the constants above
                connection.execute(f"ALTER TABLE tasks ADD COLUMN {column}")
    if 14 <= version < 16:
        _add_checkpoints(connection)
    if 14 <= version < 17:
        connection.execute(
            "ALTER TABLE quest_steps ADD COLUMN critical INTEGER NOT NULL DEFAULT 0"
            " CHECK (critical IN (0, 1))"
        )
    journal = {row[1] for row in connection.execute("PRAGMA table_info(journal_entries)")}
    if journal and "level" not in journal:  # (a new database gets it from the schema)
        connection.execute(f"ALTER TABLE journal_entries ADD COLUMN {JOURNAL_LEVEL_COLUMN}")


def _add_checkpoints(connection: sqlite3.Connection) -> None:
    """Version 16 gave quest steps checkpoints and notes, and stages their settings."""
    connection.execute(
        "ALTER TABLE board_quests ADD COLUMN stages TEXT NOT NULL DEFAULT '{}'"
        " CHECK (typeof(stages) = 'text' AND length(stages) <= 20000)"
    )
    connection.execute(
        "ALTER TABLE quest_steps ADD COLUMN gate INTEGER NOT NULL DEFAULT 0 CHECK (gate IN (0, 1))"
    )
    connection.execute(
        "ALTER TABLE quest_steps ADD COLUMN notes TEXT NOT NULL DEFAULT ''"
        " CHECK (typeof(notes) = 'text' AND length(notes) <= 2000)"
    )


def _mark_checkpoints(connection: sqlite3.Connection) -> None:
    """Make each step written as "Checkpoint: ..." a checkpoint, without the word."""
    connection.execute(
        "UPDATE quest_steps SET gate = 1, title = trim(substr(title, 12))"
        " WHERE lower(substr(title, 1, 11)) = 'checkpoint:'"
        " AND length(trim(substr(title, 12))) > 0"
    )


def _upgrade_from_v1(connection: sqlite3.Connection) -> None:
    """Version 1 had plain to-do tasks: keep the unfinished ones as catalogue items."""
    rarity = {"high": "rare", "medium": "uncommon", "low": "common"}
    for row in connection.execute("SELECT * FROM tasks_v1 WHERE status != 'done'").fetchall():
        connection.execute(
            "INSERT INTO tasks (title, rarity, skills, created_at) VALUES (?, ?, ?, ?)",
            (
                row["title"],
                rarity.get(row["priority"], "common"),
                skills_to_text(suggest_skills(row["title"]) or (DEFAULT_SKILL,)),
                row["created_at"],
            ),
        )
    connection.execute("DROP TABLE tasks_v1")


def _upgrade_from_v2(connection: sqlite3.Connection) -> None:
    """Version 2 had daily/weekly/monthly quests: carry them, their history and XP over."""
    connection.execute(
        """
        INSERT INTO tasks (id, title, rarity, skills, created_at, archived)
        SELECT q.id, q.title,
               CASE q.cadence
                   WHEN 'daily' THEN 'common'
                   WHEN 'weekly' THEN 'uncommon'
                   WHEN 'monthly' THEN 'rare'
                   ELSE CASE q.priority WHEN 'high' THEN 'rare'
                                        WHEN 'medium' THEN 'uncommon'
                                        ELSE 'common' END
               END,
               q.skills, q.created_at,
               CASE WHEN q.title = 'Write in the journal' THEN 1
                    WHEN q.cadence = 'once'
                         AND EXISTS (SELECT 1 FROM completions c WHERE c.quest_id = q.id)
                    THEN 1
                    ELSE q.archived END
        FROM quests q
        """
    )
    connection.execute(
        "INSERT OR IGNORE INTO logs (id, task_id, day, logged_at)"
        " SELECT id, quest_id, substr(completed_at, 1, 10), completed_at FROM completions"
    )
    connection.execute(
        "INSERT INTO awards (log_id, skill, amount)"
        " SELECT completion_id, skill, amount FROM xp_awards"
        " WHERE completion_id IN (SELECT id FROM logs)"
    )
    run_script(connection, "DROP TABLE xp_awards; DROP TABLE completions; DROP TABLE quests;")


def categorise(connection: sqlite3.Connection) -> None:
    """Give every uncategorised task a category."""
    rows = connection.execute("SELECT id, title FROM tasks WHERE category = 'other'").fetchall()
    connection.executemany(
        "UPDATE tasks SET category = ? WHERE id = ?",
        [(guess_category(row["title"]).value, row["id"]) for row in rows],
    )


def _fill_catalogue(connection: sqlite3.Connection) -> None:
    """Give a database from before the catalogue (schema 4) the default tasks.

    Anything already there by name is skipped. A brand-new database starts with
    no tasks: its owner picks them in the routine survey.
    """
    existing = {
        row[0].casefold()
        for row in connection.execute("SELECT title FROM tasks WHERE archived = 0")
    }
    stamp = now_text()
    connection.executemany(
        "INSERT INTO tasks (uid, title, rarity, skills, created_at, category)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                catalogue_uid(item.title),
                item.title,
                item.rarity.value,
                skills_to_text(item.skills),
                stamp,
                item.category.value,
            )
            for item in CATALOGUE
            if item.title.casefold() not in existing
        ],
    )


def ensure_journal_task(connection: sqlite3.Connection) -> None:
    """Create the automatic journal task and credit past journal days."""
    if connection.execute("SELECT 1 FROM tasks WHERE kind = 'journal'").fetchone():
        return
    cursor = connection.execute(
        "INSERT INTO tasks (uid, title, rarity, skills, kind, created_at)"
        " VALUES (?, ?, 'common', ?, 'journal', ?)",
        (JOURNAL_TASK_UID, JOURNAL_TASK_TITLE, skills_to_text(JOURNAL_SKILLS), now_text()),
    )
    task_id = cursor.lastrowid
    for row in connection.execute(
        "SELECT entry_date, count(*) FROM journal_entries GROUP BY entry_date"
    ).fetchall():
        tier = journal_tier(row[1])
        if tier is None:
            continue
        log = connection.execute(
            "INSERT INTO logs (task_id, day, logged_at) VALUES (?, ?, ?)",
            (task_id, row[0], now_text()),
        )
        connection.executemany(
            "INSERT INTO awards (log_id, skill, amount) VALUES (?, ?, ?)",
            [(log.lastrowid, skill.value, tier.xp) for skill in JOURNAL_SKILLS],
        )
