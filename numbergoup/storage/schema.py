"""The database schema, and upgrades from every earlier version of it."""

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
from numbergoup.storage.script import run_script
from numbergoup.storage.stamps import add_columns, assign_ids, install

SCHEMA_VERSION = 20  # 7: sync; 8: stats; 9: ledger; 10: events; 11: budget; 12: notes;
#                     13: goals; 14: quests; 15: D&D stats; 16: checkpoints, notes, stages;
#                     17: critical steps; 18: monthly and yearly tasks; 19: usage counts;
#                     20: secrets found


DATED_COLUMNS = (
    "month_day INTEGER NOT NULL DEFAULT 0"  # monthly or yearly on this day, 0 = not
    " CHECK (typeof(month_day) = 'integer' AND month_day BETWEEN 0 AND 31)",
    "month INTEGER NOT NULL DEFAULT 0"  # yearly in this month, 0 = monthly
    " CHECK (typeof(month) = 'integer' AND month BETWEEN 0 AND 12)",
    "due_from TEXT NOT NULL DEFAULT ''"  # ISO day it was scheduled; earlier dates aren't due
    " CHECK (typeof(due_from) = 'text' AND length(due_from) <= 10)",
)
"""The tasks' monthly and yearly schedule (schema 18), as in ``CREATE TABLE`` and added."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT    NOT NULL,              -- ISO date the bullet is filed under
    position    REAL    NOT NULL,              -- order of bullets within the day
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS journal_by_date ON journal_entries (entry_date, position);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL CHECK (length(trim(title)) > 0),
    rarity      TEXT    NOT NULL
                        CHECK (rarity IN ('common', 'uncommon', 'rare', 'epic', 'legendary')),
    skills      TEXT    NOT NULL CHECK (length(skills) > 0),   -- e.g. 'strength,charisma'
    kind        TEXT    NOT NULL DEFAULT 'normal' CHECK (kind IN ('normal', 'journal')),
    created_at  TEXT    NOT NULL,
    archived    INTEGER NOT NULL DEFAULT 0,    -- deleted tasks are kept so earned XP stays
    category    TEXT    NOT NULL DEFAULT 'other',
    starred     INTEGER NOT NULL DEFAULT 0,    -- 1 = pinned to Daily tasks
    weekdays    INTEGER NOT NULL DEFAULT 0     -- schedule bits, Monday = 1 ... Sunday = 64
                        CHECK (weekdays BETWEEN 0 AND 127),
{DATED}
);
CREATE INDEX IF NOT EXISTS tasks_by_category ON tasks (category);

CREATE TABLE IF NOT EXISTS logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     INTEGER NOT NULL REFERENCES tasks (id),
    day         TEXT    NOT NULL,              -- ISO date the task was done
    logged_at   TEXT    NOT NULL,
    UNIQUE (task_id, day)
);
CREATE INDEX IF NOT EXISTS logs_by_day ON logs (day);

CREATE TABLE IF NOT EXISTS awards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id      INTEGER NOT NULL REFERENCES logs (id) ON DELETE CASCADE,
    skill       TEXT    NOT NULL CHECK (skill IN ('strength', 'dexterity', 'constitution',
                                                  'intelligence', 'wisdom', 'charisma')),
    amount      INTEGER NOT NULL CHECK (amount >= 0)
);

CREATE TABLE IF NOT EXISTS notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL DEFAULT '',
    body        TEXT    NOT NULL,              -- JSON array of bullet strings
    colour      TEXT    NOT NULL DEFAULT 'blue'
                        CHECK (colour IN ('yellow', 'pink', 'blue', 'green', 'purple')),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    game        TEXT    NOT NULL,              -- e.g. 'taproom'
    action      TEXT    NOT NULL,              -- e.g. 'buy'
    data        TEXT    NOT NULL DEFAULT '{}', -- JSON object
    at          TEXT    NOT NULL               -- ISO time, UTC
);
CREATE INDEX IF NOT EXISTS ledger_by_game ON ledger (game);

CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    time        TEXT    NOT NULL DEFAULT ''                         -- '' (all day) or HH:MM
                        CHECK (time = '' OR (time GLOB '[0-2][0-9]:[0-5][0-9]'
                                             AND time < '24:00')),
    title       TEXT    NOT NULL CHECK (length(trim(title)) > 0 AND length(title) <= 200),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS events_by_day ON events (day, time);

CREATE TABLE IF NOT EXISTS usage (            -- what's done in the app: a device's day
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    device      TEXT    NOT NULL CHECK (typeof(device) = 'text'
                                        AND length(device) BETWEEN 1 AND 64),
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    counts      TEXT    NOT NULL DEFAULT '{}'                       -- JSON: counter -> count
                        CHECK (typeof(counts) = 'text' AND length(counts) <= 2000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS secrets (          -- the secrets found (uid: secret-<key>)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    key         TEXT    NOT NULL CHECK (typeof(key) = 'text' AND length(key) BETWEEN 1 AND 40),
    found_on    TEXT    NOT NULL CHECK (date(found_on) IS found_on),  -- ISO date
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS day_notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    position    REAL    NOT NULL                                    -- order within the day
                        CHECK (typeof(position) IN ('real', 'integer')),
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 200),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS day_notes_by_day ON day_notes (day, position);

CREATE TABLE IF NOT EXISTS budget_categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL CHECK (length(trim(name)) > 0 AND length(name) <= 40),
    flow        TEXT    NOT NULL CHECK (flow IN ('income', 'spending')),
    amount      INTEGER NOT NULL                                    -- cents a month
                        CHECK (typeof(amount) = 'integer'
                               AND amount BETWEEN 0 AND 100000000000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS budget_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    category    TEXT    NOT NULL                                    -- its category's name
                        CHECK (length(trim(category)) > 0 AND length(category) <= 40),
    flow        TEXT    NOT NULL CHECK (flow IN ('income', 'spending')),
    amount      INTEGER NOT NULL                                    -- cents
                        CHECK (typeof(amount) = 'integer'
                               AND amount BETWEEN 1 AND 100000000000),
    note        TEXT    NOT NULL DEFAULT '' CHECK (length(note) <= 200),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS budget_entries_by_day ON budget_entries (day);

CREATE TABLE IF NOT EXISTS budget_goals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL CHECK (length(trim(name)) > 0 AND length(name) <= 40),
    target      INTEGER NOT NULL                                    -- cents
                        CHECK (typeof(target) = 'integer'
                               AND target BETWEEN 1 AND 100000000000),
    due         TEXT    NOT NULL DEFAULT ''                         -- '' or an ISO date
                        CHECK (due = '' OR date(due) IS due),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS budget_contributions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    goal        TEXT    NOT NULL                                    -- its goal's name
                        CHECK (length(trim(goal)) > 0 AND length(goal) <= 40),
    amount      INTEGER NOT NULL                                    -- cents
                        CHECK (typeof(amount) = 'integer'
                               AND amount BETWEEN 1 AND 100000000000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS budget_contributions_by_day ON budget_contributions (day);

CREATE TABLE IF NOT EXISTS board_quests (    -- the Quest Board's (v2's "quests" were tasks)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL CHECK (typeof(title) = 'text'
                                        AND length(trim(title)) > 0 AND length(title) <= 80),
    summary     TEXT    NOT NULL DEFAULT ''
                        CHECK (typeof(summary) = 'text' AND length(summary) <= 300),
    stages      TEXT    NOT NULL DEFAULT '{}'                       -- its stages' settings
                        CHECK (typeof(stages) = 'text' AND length(stages) <= 20000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS quest_steps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    quest       TEXT    NOT NULL                                    -- its quest's uid
                        CHECK (typeof(quest) = 'text' AND length(quest) BETWEEN 1 AND 64),
    stage       TEXT    NOT NULL DEFAULT ''
                        CHECK (typeof(stage) = 'text' AND length(stage) <= 80),
    position    REAL    NOT NULL                                    -- order within the quest
                        CHECK (typeof(position) IN ('real', 'integer')),
    title       TEXT    NOT NULL CHECK (typeof(title) = 'text'
                                        AND length(trim(title)) > 0 AND length(title) <= 200),
    details     TEXT    NOT NULL DEFAULT ''
                        CHECK (typeof(details) = 'text' AND length(details) <= 1000),
    done        TEXT    NOT NULL DEFAULT ''                         -- '' or the ISO day done
                        CHECK (done = '' OR date(done) IS done),
    gate        INTEGER NOT NULL DEFAULT 0 CHECK (gate IN (0, 1)),  -- a milestone step
    notes       TEXT    NOT NULL DEFAULT ''
                        CHECK (typeof(notes) = 'text' AND length(notes) <= 2000),
    critical    INTEGER NOT NULL DEFAULT 0 CHECK (critical IN (0, 1)),  -- done in order
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS quest_steps_by_quest ON quest_steps (quest, position);

CREATE TABLE IF NOT EXISTS settings (
    key         TEXT    PRIMARY KEY,
    value       TEXT    NOT NULL               -- JSON-encoded
);
""".replace("{DATED}", ",\n".join(f"    {column}" for column in DATED_COLUMNS))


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
