"""The database schema: its version, its tables and their columns.

How a database reaches it, from a new file or from any earlier version, is
:mod:`~numbergoup.storage.upgrade`.
"""

SCHEMA_VERSION = 22  # 7: sync; 8: stats; 9: ledger; 10: events; 11: budget; 12: notes;
#                     13: goals; 14: quests; 15: D&D stats; 16: checkpoints, notes, stages;
#                     17: critical steps; 18: monthly and yearly tasks; 19: usage counts;
#                     20: secrets found; 21: Vaults of the Ancients in play;
#                     22: journal bullet levels


DATED_COLUMNS = (
    "month_day INTEGER NOT NULL DEFAULT 0"  # monthly or yearly on this day, 0 = not
    " CHECK (typeof(month_day) = 'integer' AND month_day BETWEEN 0 AND 31)",
    "month INTEGER NOT NULL DEFAULT 0"  # yearly in this month, 0 = monthly
    " CHECK (typeof(month) = 'integer' AND month BETWEEN 0 AND 12)",
    "due_from TEXT NOT NULL DEFAULT ''"  # ISO day it was scheduled; earlier dates aren't due
    " CHECK (typeof(due_from) = 'text' AND length(due_from) <= 10)",
)
"""The tasks' monthly and yearly schedule (schema 18), as in ``CREATE TABLE`` and added."""

JOURNAL_LEVEL_COLUMN = (
    "level INTEGER NOT NULL DEFAULT 0"  # how far under the bullet above (schema 22)
    " CHECK (typeof(level) = 'integer' AND level BETWEEN 0 AND 3)"
)
"""A journal bullet's level, as in ``CREATE TABLE`` and added."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT    NOT NULL,              -- ISO date the bullet is filed under
    position    REAL    NOT NULL,              -- order of bullets within the day
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL,
    {JOURNAL_LEVEL}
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

CREATE TABLE IF NOT EXISTS vaults (            -- Vaults of the Ancients in play (never synced)
    mode        TEXT    PRIMARY KEY
                        CHECK (typeof(mode) = 'text' AND length(mode) BETWEEN 1 AND 20),
    form        TEXT    NOT NULL                   -- JSON, as Magical Locks keeps it
                        CHECK (typeof(form) = 'text' AND length(form) <= 2097152),
    updated_at  TEXT    NOT NULL
);
""".replace("{DATED}", ",\n".join(f"    {column}" for column in DATED_COLUMNS)).replace(
    "{JOURNAL_LEVEL}", JOURNAL_LEVEL_COLUMN
)
