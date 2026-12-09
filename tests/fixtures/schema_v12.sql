-- A profile's database at schema 12 (made by Number Go Up 0.6, with day notes), for tests/test_goals.py.
BEGIN TRANSACTION;
CREATE TABLE awards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id      INTEGER NOT NULL REFERENCES logs (id) ON DELETE CASCADE,
    skill       TEXT    NOT NULL CHECK (skill IN ('strength', 'dexterity', 'constitution',
                                                  'intelligence', 'wisdom', 'charisma')),
    amount      INTEGER NOT NULL CHECK (amount >= 0)
);
INSERT INTO "awards" VALUES(1,1,'strength',10);
INSERT INTO "awards" VALUES(2,2,'wisdom',10);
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
INSERT INTO "budget_categories" VALUES(1,'Wages','income',320000,'2026-12-10T00:44:59','2026-12-10T00:44:59','e866e6313b6f43fe9da46ab7de97ce14','1796823899476-0000-f2df0242ac3c0257');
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
INSERT INTO "budget_entries" VALUES(1,'2026-12-03','Wages','income',160000,'First half','2026-12-10T00:44:59','2026-12-10T00:44:59','56283d48d21e414d8e0609c2694f0708','1796823899481-0000-f2df0242ac3c0257');
CREATE TABLE day_notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    day         TEXT    NOT NULL CHECK (date(day) IS day),          -- ISO date
    position    REAL    NOT NULL                                    -- order within the day
                        CHECK (typeof(position) IN ('real', 'integer')),
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0 AND length(text) <= 200),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "day_notes" VALUES(1,'2026-12-03',1.0,'Bring the forms','2026-12-10T00:44:59','2026-12-10T00:44:59','24a9f4f45ab44907a41fa2f68094c685','1796823899487-0000-f2df0242ac3c0257');
CREATE TABLE device (
    one         INTEGER PRIMARY KEY CHECK (one = 1),   -- a single row
    id          TEXT    NOT NULL                       -- this device's id
);
INSERT INTO "device" VALUES(1,'f2df0242ac3c0257');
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
INSERT INTO "events" VALUES(1,'2026-12-03','','Market day','2026-12-10T00:44:59','2026-12-10T00:44:59','4ca7af4d0bf8469b88ad2a8d6793ae26','1796823899464-0000-f2df0242ac3c0257');
INSERT INTO "events" VALUES(2,'2026-12-04','19:00','Guild meeting','2026-12-10T00:44:59','2026-12-10T00:44:59','b668af939428462eaa290880f53a2ea3','1796823899469-0000-f2df0242ac3c0257');
CREATE TABLE journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT    NOT NULL,              -- ISO date the bullet is filed under
    position    REAL    NOT NULL,              -- order of bullets within the day
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "journal_entries" VALUES(1,'2026-12-03',1.0,'Walked to the market','2026-12-10T00:44:59','2026-12-10T00:44:59','c15fd03f18d1462b90701ce67ed30030','1796823899450-0000-f2df0242ac3c0257');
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
INSERT INTO "logs" VALUES(1,2,'2026-12-03','2026-12-10T00:44:59','afc6bc2b128c4e7e94bd5dad57a11840@2026-12-03','1796823899441-0000-f2df0242ac3c0257');
INSERT INTO "logs" VALUES(2,1,'2026-12-03','2026-12-10T00:44:59','db9c5b829e7353d2b95f6637a2dcf255@2026-12-03','1796823899456-0000-f2df0242ac3c0257');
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
                        CHECK (weekdays BETWEEN 0 AND 127)
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "tasks" VALUES(1,'Keep the journal','common','wisdom','journal','2026-12-10T00:44:59',0,'other',0,0,'db9c5b829e7353d2b95f6637a2dcf255','1796823899421-0000-f2df0242ac3c0257');
INSERT INTO "tasks" VALUES(2,'Water the ferns','common','strength','normal','2026-12-10T00:44:59',0,'self_care',1,0,'afc6bc2b128c4e7e94bd5dad57a11840','1796823899434-0000-f2df0242ac3c0257');
CREATE TABLE tombstones (
    uid         TEXT    PRIMARY KEY,           -- the deleted row's uid
    kind        TEXT    NOT NULL,              -- task, journal, log, note, ledger, event, ...
    stamp       TEXT    NOT NULL               -- when it was deleted
);
CREATE INDEX journal_by_date ON journal_entries (entry_date, position);
CREATE INDEX tasks_by_category ON tasks (category);
CREATE INDEX logs_by_day ON logs (day);
CREATE INDEX ledger_by_game ON ledger (game);
CREATE INDEX events_by_day ON events (day, time);
CREATE INDEX day_notes_by_day ON day_notes (day, position);
CREATE INDEX budget_entries_by_day ON budget_entries (day);
CREATE UNIQUE INDEX tasks_by_uid ON tasks (uid) WHERE uid != '';
CREATE UNIQUE INDEX journal_entries_by_uid ON journal_entries (uid) WHERE uid != '';
CREATE UNIQUE INDEX logs_by_uid ON logs (uid) WHERE uid != '';
CREATE UNIQUE INDEX notes_by_uid ON notes (uid) WHERE uid != '';
CREATE UNIQUE INDEX ledger_by_uid ON ledger (uid) WHERE uid != '';
CREATE UNIQUE INDEX events_by_uid ON events (uid) WHERE uid != '';
CREATE UNIQUE INDEX budget_categories_by_uid ON budget_categories (uid) WHERE uid != '';
CREATE UNIQUE INDEX budget_entries_by_uid ON budget_entries (uid) WHERE uid != '';
CREATE UNIQUE INDEX day_notes_by_uid ON day_notes (uid) WHERE uid != '';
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
INSERT INTO "sqlite_sequence" VALUES('logs',2);
INSERT INTO "sqlite_sequence" VALUES('awards',2);
INSERT INTO "sqlite_sequence" VALUES('journal_entries',1);
INSERT INTO "sqlite_sequence" VALUES('events',2);
INSERT INTO "sqlite_sequence" VALUES('budget_categories',1);
INSERT INTO "sqlite_sequence" VALUES('budget_entries',1);
INSERT INTO "sqlite_sequence" VALUES('day_notes',1);
COMMIT;
