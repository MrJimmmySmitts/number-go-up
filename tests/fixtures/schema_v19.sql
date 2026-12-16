-- A profile's database at schema 19 (Number Go Up 0.9, before secrets), with banana written 10 times, for tests/test_secrets.py.
BEGIN TRANSACTION;
CREATE TABLE awards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id      INTEGER NOT NULL REFERENCES logs (id) ON DELETE CASCADE,
    skill       TEXT    NOT NULL CHECK (skill IN ('strength', 'dexterity', 'constitution',
                                                  'intelligence', 'wisdom', 'charisma')),
    amount      INTEGER NOT NULL CHECK (amount >= 0)
);
INSERT INTO "awards" VALUES(1,1,'strength',10);
INSERT INTO "awards" VALUES(11,11,'wisdom',150);
CREATE TABLE board_quests (    -- the Quest Board's (v2's "quests" were tasks)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL CHECK (typeof(title) = 'text'
                                        AND length(trim(title)) > 0 AND length(title) <= 80),
    summary     TEXT    NOT NULL DEFAULT ''
                        CHECK (typeof(summary) = 'text' AND length(summary) <= 300),
    stages      TEXT    NOT NULL DEFAULT '{}'                       -- its stages' settings
                        CHECK (typeof(stages) = 'text' AND length(stages) <= 20000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE budget_categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL CHECK (length(trim(name)) > 0 AND length(name) <= 40),
    flow        TEXT    NOT NULL CHECK (flow IN ('income', 'spending')),
    amount      INTEGER NOT NULL                                    -- cents a month
                        CHECK (typeof(amount) = 'integer'
                               AND amount BETWEEN 0 AND 100000000000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE budget_contributions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    goal        TEXT    NOT NULL                                    -- its goal's name
                        CHECK (length(trim(goal)) > 0 AND length(goal) <= 40),
    amount      INTEGER NOT NULL                                    -- cents
                        CHECK (typeof(amount) = 'integer'
                               AND amount BETWEEN 1 AND 100000000000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE budget_entries (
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
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE budget_goals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL CHECK (length(trim(name)) > 0 AND length(name) <= 40),
    target      INTEGER NOT NULL                                    -- cents
                        CHECK (typeof(target) = 'integer'
                               AND target BETWEEN 1 AND 100000000000),
    due         TEXT    NOT NULL DEFAULT ''                         -- '' or an ISO date
                        CHECK (due = '' OR date(due) IS due),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE day_notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    position    REAL    NOT NULL                                    -- order within the day
                        CHECK (typeof(position) IN ('real', 'integer')),
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 200),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE device (
    one         INTEGER PRIMARY KEY CHECK (one = 1),   -- a single row
    id          TEXT    NOT NULL                       -- this device's id
);
INSERT INTO "device" VALUES(1,'485d73a759043e04');
CREATE TABLE events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    time        TEXT    NOT NULL DEFAULT ''                         -- '' (all day) or HH:MM
                        CHECK (time = '' OR (time GLOB '[0-2][0-9]:[0-5][0-9]'
                                             AND time < '24:00')),
    title       TEXT    NOT NULL CHECK (length(trim(title)) > 0 AND length(title) <= 200),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT    NOT NULL,              -- ISO date the bullet is filed under
    position    REAL    NOT NULL,              -- order of bullets within the day
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "journal_entries" VALUES(1,'2026-12-16',1.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','6d1e97752bdb43d5ac8be51e1d69a3b2','1797404350814-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(2,'2026-12-16',0.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','87f3f496426a46f6a6c2b9f691b22ae4','1797404350833-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(3,'2026-12-16',-1.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','db5c0f35d6c44b87ae9c6943f0982754','1797404350851-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(4,'2026-12-16',-2.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','c40c3a4bf9b84f2b88d7ac24438d9bb8','1797404350869-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(5,'2026-12-16',-3.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','b053809e435f42f59e1564cf49cbecc9','1797404350887-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(6,'2026-12-16',-4.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','6631b2298d10449e9a3f8c9c53683a8d','1797404350902-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(7,'2026-12-16',-5.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','bd2247cb2d2244599e777ade16782bf1','1797404350912-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(8,'2026-12-16',-6.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','3c98f9e7511e40c2b0fe14c72a6a1979','1797404350923-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(9,'2026-12-16',-7.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','edf97810717446859db5a0064c23ceaf','1797404350941-0000-485d73a759043e04');
INSERT INTO "journal_entries" VALUES(10,'2026-12-16',-8.0,'banana','2026-12-16T17:59:10','2026-12-16T17:59:10','bac4bf6d4ecb4899835f415d3e55bd58','1797404350958-0000-485d73a759043e04');
CREATE TABLE ledger (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    game        TEXT    NOT NULL,              -- e.g. 'taproom'
    action      TEXT    NOT NULL,              -- e.g. 'buy'
    data        TEXT    NOT NULL DEFAULT '{}', -- JSON object
    at          TEXT    NOT NULL               -- ISO time, UTC
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     INTEGER NOT NULL REFERENCES tasks (id),
    day         TEXT    NOT NULL,              -- ISO date the task was done
    logged_at   TEXT    NOT NULL, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '',
    UNIQUE (task_id, day)
);
INSERT INTO "logs" VALUES(1,2,'2026-12-16','2026-12-16T17:59:10','a513a187ade24404b7fd97733049085e@2026-12-16','1797404350806-0000-485d73a759043e04');
INSERT INTO "logs" VALUES(11,1,'2026-12-16','2026-12-16T17:59:10','db9c5b829e7353d2b95f6637a2dcf255@2026-12-16','1797404350967-0001-485d73a759043e04');
CREATE TABLE notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL DEFAULT '',
    body        TEXT    NOT NULL,              -- JSON array of bullet strings
    colour      TEXT    NOT NULL DEFAULT 'blue'
                        CHECK (colour IN ('yellow', 'pink', 'blue', 'green', 'purple')),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE peers (
    device      TEXT    PRIMARY KEY,           -- a linked device's id
    name        TEXT    NOT NULL,
    synced_to   TEXT    NOT NULL DEFAULT '',   -- it has our changes up to this stamp
    last_synced TEXT                           -- when we last synced with it
);
CREATE TABLE quest_steps (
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
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE settings (
    key         TEXT    PRIMARY KEY,
    value       TEXT    NOT NULL               -- JSON-encoded
, stamp TEXT NOT NULL DEFAULT '');
CREATE TABLE tasks (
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
    month_day INTEGER NOT NULL DEFAULT 0 CHECK (typeof(month_day) = 'integer' AND month_day BETWEEN 0 AND 31),
    month INTEGER NOT NULL DEFAULT 0 CHECK (typeof(month) = 'integer' AND month BETWEEN 0 AND 12),
    due_from TEXT NOT NULL DEFAULT '' CHECK (typeof(due_from) = 'text' AND length(due_from) <= 10)
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "tasks" VALUES(1,'Keep the journal','common','wisdom','journal','2026-12-16T17:59:10',0,'other',0,0,0,0,'','db9c5b829e7353d2b95f6637a2dcf255','1797404350777-0000-485d73a759043e04');
INSERT INTO "tasks" VALUES(2,'Stretch','common','strength','normal','2026-12-16T17:59:10',0,'fitness',1,0,0,0,'','a513a187ade24404b7fd97733049085e','1797404350797-0000-485d73a759043e04');
CREATE TABLE tombstones (
    uid         TEXT    PRIMARY KEY,           -- the deleted row's uid
    kind        TEXT    NOT NULL,              -- task, journal, log, note, ledger, event, ...
    stamp       TEXT    NOT NULL               -- when it was deleted
);
CREATE TABLE usage (            -- what's done in the app: a device's day
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    device      TEXT    NOT NULL CHECK (typeof(device) = 'text'
                                        AND length(device) BETWEEN 1 AND 64),
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    counts      TEXT    NOT NULL DEFAULT '{}'                       -- JSON: counter -> count
                        CHECK (typeof(counts) = 'text' AND length(counts) <= 2000),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "usage" VALUES(1,'485d73a759043e04','2026-12-16','{"clicks": 3}','2026-12-16T17:59:10','2026-12-16T17:59:10','485d73a759043e04@2026-12-16','1797404350976-0000-485d73a759043e04');
CREATE INDEX journal_by_date ON journal_entries (entry_date, position);
CREATE INDEX tasks_by_category ON tasks (category);
CREATE INDEX logs_by_day ON logs (day);
CREATE INDEX ledger_by_game ON ledger (game);
CREATE INDEX events_by_day ON events (day, time);
CREATE INDEX day_notes_by_day ON day_notes (day, position);
CREATE INDEX budget_entries_by_day ON budget_entries (day);
CREATE INDEX budget_contributions_by_day ON budget_contributions (day);
CREATE INDEX quest_steps_by_quest ON quest_steps (quest, position);
CREATE UNIQUE INDEX tasks_by_uid ON tasks (uid) WHERE uid != '';
CREATE UNIQUE INDEX journal_entries_by_uid ON journal_entries (uid) WHERE uid != '';
CREATE UNIQUE INDEX logs_by_uid ON logs (uid) WHERE uid != '';
CREATE UNIQUE INDEX notes_by_uid ON notes (uid) WHERE uid != '';
CREATE UNIQUE INDEX ledger_by_uid ON ledger (uid) WHERE uid != '';
CREATE UNIQUE INDEX events_by_uid ON events (uid) WHERE uid != '';
CREATE UNIQUE INDEX budget_categories_by_uid ON budget_categories (uid) WHERE uid != '';
CREATE UNIQUE INDEX budget_entries_by_uid ON budget_entries (uid) WHERE uid != '';
CREATE UNIQUE INDEX day_notes_by_uid ON day_notes (uid) WHERE uid != '';
CREATE UNIQUE INDEX budget_goals_by_uid ON budget_goals (uid) WHERE uid != '';
CREATE UNIQUE INDEX budget_contributions_by_uid ON budget_contributions (uid) WHERE uid != '';
CREATE UNIQUE INDEX board_quests_by_uid ON board_quests (uid) WHERE uid != '';
CREATE UNIQUE INDEX quest_steps_by_uid ON quest_steps (uid) WHERE uid != '';
CREATE UNIQUE INDEX usage_by_uid ON usage (uid) WHERE uid != '';
CREATE TRIGGER tasks_stamp_insert AFTER INSERT ON tasks
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE tasks
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER tasks_stamp_update AFTER UPDATE ON tasks
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE tasks SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER tasks_tombstone AFTER DELETE ON tasks
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'task', ngu_stamp());
END;
CREATE TRIGGER journal_entries_stamp_insert AFTER INSERT ON journal_entries
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE journal_entries
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER journal_entries_stamp_update AFTER UPDATE ON journal_entries
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE journal_entries SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER journal_entries_tombstone AFTER DELETE ON journal_entries
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'journal', ngu_stamp());
END;
CREATE TRIGGER logs_stamp_insert AFTER INSERT ON logs
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE logs
    SET uid = CASE NEW.uid WHEN '' THEN coalesce(nullif((SELECT t.uid FROM tasks t WHERE t.id = NEW.task_id), '') || '@' || NEW.day, '') ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    DELETE FROM tombstones WHERE uid = (SELECT uid FROM logs WHERE id = NEW.id);
END;
CREATE TRIGGER logs_stamp_update AFTER UPDATE ON logs
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE logs SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER logs_tombstone AFTER DELETE ON logs
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'log', ngu_stamp());
END;
CREATE TRIGGER notes_stamp_insert AFTER INSERT ON notes
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE notes
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER notes_stamp_update AFTER UPDATE ON notes
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE notes SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER notes_tombstone AFTER DELETE ON notes
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'note', ngu_stamp());
END;
CREATE TRIGGER ledger_stamp_insert AFTER INSERT ON ledger
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE ledger
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER ledger_stamp_update AFTER UPDATE ON ledger
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE ledger SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER ledger_tombstone AFTER DELETE ON ledger
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'ledger', ngu_stamp());
END;
CREATE TRIGGER events_stamp_insert AFTER INSERT ON events
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE events
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER events_stamp_update AFTER UPDATE ON events
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE events SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER events_tombstone AFTER DELETE ON events
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'event', ngu_stamp());
END;
CREATE TRIGGER budget_categories_stamp_insert AFTER INSERT ON budget_categories
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE budget_categories
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER budget_categories_stamp_update AFTER UPDATE ON budget_categories
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE budget_categories SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER budget_categories_tombstone AFTER DELETE ON budget_categories
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'budget_category', ngu_stamp());
END;
CREATE TRIGGER budget_entries_stamp_insert AFTER INSERT ON budget_entries
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE budget_entries
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER budget_entries_stamp_update AFTER UPDATE ON budget_entries
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE budget_entries SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER budget_entries_tombstone AFTER DELETE ON budget_entries
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'budget_entry', ngu_stamp());
END;
CREATE TRIGGER day_notes_stamp_insert AFTER INSERT ON day_notes
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE day_notes
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER day_notes_stamp_update AFTER UPDATE ON day_notes
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE day_notes SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER day_notes_tombstone AFTER DELETE ON day_notes
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'day_note', ngu_stamp());
END;
CREATE TRIGGER budget_goals_stamp_insert AFTER INSERT ON budget_goals
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE budget_goals
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER budget_goals_stamp_update AFTER UPDATE ON budget_goals
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE budget_goals SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER budget_goals_tombstone AFTER DELETE ON budget_goals
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'budget_goal', ngu_stamp());
END;
CREATE TRIGGER budget_contributions_stamp_insert AFTER INSERT ON budget_contributions
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE budget_contributions
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER budget_contributions_stamp_update AFTER UPDATE ON budget_contributions
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE budget_contributions SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER budget_contributions_tombstone AFTER DELETE ON budget_contributions
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'budget_contribution', ngu_stamp());
END;
CREATE TRIGGER board_quests_stamp_insert AFTER INSERT ON board_quests
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE board_quests
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER board_quests_stamp_update AFTER UPDATE ON board_quests
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE board_quests SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER board_quests_tombstone AFTER DELETE ON board_quests
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'quest', ngu_stamp());
END;
CREATE TRIGGER quest_steps_stamp_insert AFTER INSERT ON quest_steps
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE quest_steps
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER quest_steps_stamp_update AFTER UPDATE ON quest_steps
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE quest_steps SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER quest_steps_tombstone AFTER DELETE ON quest_steps
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'quest_step', ngu_stamp());
END;
CREATE TRIGGER usage_stamp_insert AFTER INSERT ON usage
WHEN NEW.uid = '' OR NEW.stamp = ''
BEGIN
    UPDATE usage
    SET uid = CASE NEW.uid WHEN '' THEN ngu_uid() ELSE NEW.uid END,
        stamp = CASE NEW.stamp WHEN '' THEN ngu_stamp() ELSE NEW.stamp END
    WHERE id = NEW.id;
    
END;
CREATE TRIGGER usage_stamp_update AFTER UPDATE ON usage
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE usage SET stamp = ngu_stamp() WHERE id = NEW.id;
END;
CREATE TRIGGER usage_tombstone AFTER DELETE ON usage
WHEN OLD.uid != ''
BEGIN
    INSERT OR REPLACE INTO tombstones (uid, kind, stamp) VALUES (OLD.uid, 'usage', ngu_stamp());
END;
CREATE TRIGGER settings_stamp_insert AFTER INSERT ON settings
WHEN NEW.stamp = ''
BEGIN
    UPDATE settings SET stamp = ngu_stamp() WHERE key = NEW.key;
END;
CREATE TRIGGER settings_stamp_update AFTER UPDATE ON settings
WHEN NEW.stamp = OLD.stamp
BEGIN
    UPDATE settings SET stamp = ngu_stamp() WHERE key = NEW.key;
END;
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('tasks',2);
INSERT INTO "sqlite_sequence" VALUES('logs',11);
INSERT INTO "sqlite_sequence" VALUES('awards',11);
INSERT INTO "sqlite_sequence" VALUES('journal_entries',10);
INSERT INTO "sqlite_sequence" VALUES('usage',1);
COMMIT;
PRAGMA user_version = 19;
