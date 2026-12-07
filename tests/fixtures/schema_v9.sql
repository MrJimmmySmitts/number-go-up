-- A profile's database at schema 9 (made by Number Go Up 0.4), for tests/test_events.py.
BEGIN TRANSACTION;
CREATE TABLE awards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id      INTEGER NOT NULL REFERENCES logs (id) ON DELETE CASCADE,
    skill       TEXT    NOT NULL CHECK (skill IN ('strength', 'dexterity', 'constitution',
                                                  'intelligence', 'wisdom', 'charisma')),
    amount      INTEGER NOT NULL CHECK (amount >= 0)
);
INSERT INTO "awards" VALUES(1,1,'strength',25);
INSERT INTO "awards" VALUES(2,2,'wisdom',10);
CREATE TABLE device (
    one         INTEGER PRIMARY KEY CHECK (one = 1),   -- a single row
    id          TEXT    NOT NULL                       -- this device's id
);
INSERT INTO "device" VALUES(1,'31b451995bfbf972');
CREATE TABLE journal_entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT    NOT NULL,              -- ISO date the bullet is filed under
    position    REAL    NOT NULL,              -- order of bullets within the day
    text        TEXT    NOT NULL CHECK (length(trim(text)) > 0),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "journal_entries" VALUES(1,'2026-12-03',1.0,'Walked to the market','2026-12-07T18:16:03','2026-12-07T18:16:03','b8b8b530ca934730ac96425318511c8e','1796627763224-0000-31b451995bfbf972');
CREATE TABLE ledger (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    game        TEXT    NOT NULL,              -- e.g. 'taproom'
    action      TEXT    NOT NULL,              -- e.g. 'buy'
    data        TEXT    NOT NULL DEFAULT '{}', -- JSON object
    at          TEXT    NOT NULL               -- ISO time, UTC
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "ledger" VALUES(1,'arcade','score','{"game":"snake","score":12}','2026-12-03T09:00:00+00:00','33e741e62fa7466eb45e59485813654e','1796627763253-0000-31b451995bfbf972');
CREATE TABLE logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     INTEGER NOT NULL REFERENCES tasks (id),
    day         TEXT    NOT NULL,              -- ISO date the task was done
    logged_at   TEXT    NOT NULL, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '',
    UNIQUE (task_id, day)
);
INSERT INTO "logs" VALUES(1,2,'2026-12-03','2026-12-07T18:16:03','9898304f36774d3eabae9a12d9f6f4a5@2026-12-03','1796627763216-0000-31b451995bfbf972');
INSERT INTO "logs" VALUES(2,1,'2026-12-03','2026-12-07T18:16:03','db9c5b829e7353d2b95f6637a2dcf255@2026-12-03','1796627763232-0000-31b451995bfbf972');
CREATE TABLE notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL DEFAULT '',
    body        TEXT    NOT NULL,              -- JSON array of bullet strings
    colour      TEXT    NOT NULL DEFAULT 'blue'
                        CHECK (colour IN ('yellow', 'pink', 'blue', 'green', 'purple')),
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
, uid TEXT NOT NULL DEFAULT '', stamp TEXT NOT NULL DEFAULT '');
INSERT INTO "notes" VALUES(1,'Shopping','["Bread", "Lanterns"]','green','2026-12-07T18:16:03.240247','2026-12-07T18:16:03.240247','65b93f3bcc02467d97854491d6852610','1796627763240-0000-31b451995bfbf972');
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
INSERT INTO "settings" VALUES('tavern.layout','""','1796627763248-0000-31b451995bfbf972');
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
INSERT INTO "tasks" VALUES(1,'Keep the journal','common','wisdom','journal','2026-12-07T18:16:03',0,'other',0,0,'db9c5b829e7353d2b95f6637a2dcf255','1796627763195-0000-31b451995bfbf972');
INSERT INTO "tasks" VALUES(2,'Water the ferns','uncommon','strength','normal','2026-12-07T18:16:03',0,'self_care',1,16,'9898304f36774d3eabae9a12d9f6f4a5','1796627763208-0000-31b451995bfbf972');
CREATE TABLE tombstones (
    uid         TEXT    PRIMARY KEY,           -- the deleted row's uid
    kind        TEXT    NOT NULL,              -- task, journal, log or note
    stamp       TEXT    NOT NULL               -- when it was deleted
);
CREATE INDEX journal_by_date ON journal_entries (entry_date, position);
CREATE INDEX tasks_by_category ON tasks (category);
CREATE INDEX logs_by_day ON logs (day);
CREATE INDEX ledger_by_game ON ledger (game);
CREATE UNIQUE INDEX tasks_by_uid ON tasks (uid) WHERE uid != '';
CREATE UNIQUE INDEX journal_entries_by_uid ON journal_entries (uid) WHERE uid != '';
CREATE UNIQUE INDEX logs_by_uid ON logs (uid) WHERE uid != '';
CREATE UNIQUE INDEX notes_by_uid ON notes (uid) WHERE uid != '';
CREATE UNIQUE INDEX ledger_by_uid ON ledger (uid) WHERE uid != '';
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
INSERT INTO "sqlite_sequence" VALUES('notes',1);
INSERT INTO "sqlite_sequence" VALUES('ledger',1);
COMMIT;
