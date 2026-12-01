"""Storage: the SQLite database, its schema, migrations and daily backups."""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from numbergoup.catalogue import CATALOGUE, JOURNAL_TASK_TITLE, guess_category
from numbergoup.domain import (
    APP_NAME,
    BACKUPS_KEPT,
    Category,
    DATA_FOLDER_NAME,
    EVERY_DAY,
    JOURNAL_SKILLS,
    JournalEntry,
    LEGACY_DATABASE_NAME,
    LEGACY_FOLDER_NAME,
    LEGACY_JSON_NAME,
    MAX_LEGACY_IMPORT_BYTES,
    Note,
    NoteColour,
    Rarity,
    Skill,
    Task,
    TaskKind,
    UserError,
    WEEKDAY_NAMES,
    journal_tier,
    now_text,
    skills_from_text,
    skills_to_text,
    suggest_skills,
)

if TYPE_CHECKING:
    from numbergoup.vault import Sealer


def default_data_dir() -> Path:
    """Return the folder Number Go Up saves to on this platform."""
    override = os.environ.get("NUMBERGOUP_DATA_DIR")
    if override:
        return Path(override)
    return _platform_data_dir(DATA_FOLDER_NAME)


def _platform_data_dir(folder: str) -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home()) / folder
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / folder
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / folder.lower()


def legacy_database_paths() -> list[Path]:
    """Return where the app kept its database when it was called Daybook."""
    paths = []
    override = os.environ.get("DAYBOOK_DATA_DIR")
    if override:
        paths.append(Path(override) / LEGACY_DATABASE_NAME)
    paths.append(_platform_data_dir(LEGACY_FOLDER_NAME) / LEGACY_DATABASE_NAME)
    return paths


def adopt_legacy_database(path: Path, candidates: Iterable[Path]) -> Path | None:
    """Copy an old Daybook database to ``path`` if there is no database there yet.

    The original is left untouched. Returns the file that was copied, if any.
    """
    if path.exists():
        return None
    for candidate in candidates:
        if candidate.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            source = sqlite3.connect(f"file:{candidate}?mode=ro", uri=True)
            target = sqlite3.connect(path)
            try:
                source.backup(target)
            finally:
                target.close()
                source.close()
            return candidate
    return None


def write_atomically(path: Path, data: bytes) -> None:
    """Replace ``path`` with ``data`` so a crash leaves either the old or the new file."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    for attempt in range(5):
        try:
            os.replace(temporary, path)
            break
        except PermissionError:
            # Windows briefly refuses while a virus scanner or indexer has the file open.
            if attempt == 4:
                raise
            time.sleep(0.05 * (attempt + 1))
    restrict_permissions(path)


def restrict_permissions(path: Path) -> None:
    """Make a file or folder private to the current user, where the OS supports it.

    Windows already keeps ``%APPDATA%`` per-user, so this only acts on macOS/Linux.
    """
    if os.name == "posix":
        with contextlib.suppress(OSError):
            path.chmod(0o700 if path.is_dir() else 0o600)


SCHEMA_VERSION = 6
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
                        CHECK (weekdays BETWEEN 0 AND 127)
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

CREATE TABLE IF NOT EXISTS settings (
    key         TEXT    PRIMARY KEY,
    value       TEXT    NOT NULL               -- JSON-encoded
);
"""


class Database:
    """The SQLite database holding journal entries, tasks, logs, XP and settings.

    Without a ``sealer`` it's an ordinary SQLite file. With one (a profile's
    encrypted database), ``path`` holds the whole database encrypted: it's
    decrypted into memory on opening and written back, encrypted, after every
    change. Backups are encrypted the same way.
    """

    def __init__(
        self,
        path: Path,
        *,
        sealer: Sealer | None = None,
        shared_folder: Path | None = None,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        """Open (or create) the database at ``path``.

        ``shared_folder`` is where files shared by every profile (such as
        sounds) go; it defaults to the database's folder. ``on_close`` runs
        when the database is closed.

        An unencrypted file that can't be opened is renamed out of the way
        rather than overwritten, and a notice explains what happened.
        """
        self.path = path
        self.shared_folder = shared_folder or path.parent
        self.notice: str | None = None
        self._sealer = sealer
        self._on_close = on_close
        path.parent.mkdir(parents=True, exist_ok=True)
        restrict_permissions(path.parent)
        fresh = not path.exists()
        if sealer is not None:
            self._conn = self._connect_sealed(sealer)
            self._save()
            return
        try:
            self._conn = self._connect()
        except sqlite3.DatabaseError:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            kept = path.with_name(f"{path.stem}.unreadable-{stamp}.db")
            path.replace(kept)
            self._conn = self._connect()
            fresh = True
            self.notice = (
                f"Your database couldn't be opened, so {APP_NAME} started a new one. "
                f"The old file was kept as {kept.name}."
            )
        restrict_permissions(path)
        if fresh:
            self._import_legacy_json(path.with_name(LEGACY_JSON_NAME))

    @property
    def encrypted(self) -> bool:
        """Return whether this database is stored encrypted."""
        return self._sealer is not None

    def back_up(self, today: date) -> Path | None:
        """Copy the database into ``backups`` once a day, keeping the last few.

        Returns the new backup, or ``None`` if today's already exists.
        """
        folder = self.path.parent / "backups"
        suffix = self.path.suffix
        target = folder / f"{self.path.stem}-{today.isoformat()}{suffix}"
        if target.exists():
            return None
        folder.mkdir(exist_ok=True)
        restrict_permissions(folder)
        if self._sealer is not None:
            write_atomically(target, self._sealer.seal(self.snapshot()))
        else:
            copy = sqlite3.connect(target)
            try:
                self._conn.backup(copy)
            finally:
                copy.close()
            restrict_permissions(target)
        for old in sorted(folder.glob(f"{self.path.stem}-*{suffix}"))[:-BACKUPS_KEPT]:
            with contextlib.suppress(OSError):
                old.unlink()
        return target

    def snapshot(self) -> bytes:
        """Return the whole database as SQLite file bytes."""
        self._conn.commit()
        return self._conn.serialize()

    def _save(self) -> None:
        """Write an encrypted database back to disk (no-op for plain files)."""
        if self._sealer is not None:
            write_atomically(self.path, self._sealer.seal(self.snapshot()))

    # ----- opening and upgrading -----

    def _connect_sealed(self, sealer: Sealer) -> sqlite3.Connection:
        connection = sqlite3.connect(":memory:")
        try:
            # Keep SQLite's scratch space (big sorts, temp tables) off the disk too.
            connection.execute("PRAGMA temp_store = MEMORY")
            if self.path.exists():
                plain = sealer.unseal(self.path.read_bytes())
                connection.deserialize(plain)
            self._prepare(connection)
        except sqlite3.DatabaseError as error:
            connection.close()
            raise UserError("This profile's data is damaged and couldn't be opened.") from error
        except BaseException:
            connection.close()
            raise
        return connection

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        try:
            self._prepare(connection)
        except BaseException:
            # Close before re-raising so the file isn't left locked (Windows
            # refuses to rename a file that still has an open handle).
            connection.close()
            raise
        return connection

    def _prepare(self, connection: sqlite3.Connection) -> None:
        """Configure a fresh connection and bring its schema up to date."""
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("PRAGMA busy_timeout = 3000")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise UserError(f"This database was made by a newer version of {APP_NAME}.")
        if version == 1:
            connection.execute("ALTER TABLE tasks RENAME TO tasks_v1")
        if version == 3:
            connection.execute(
                "ALTER TABLE tasks ADD COLUMN category TEXT NOT NULL DEFAULT 'other'"
            )
            connection.execute("ALTER TABLE tasks ADD COLUMN starred INTEGER NOT NULL DEFAULT 0")
        if 3 <= version <= 5:
            connection.execute(
                "ALTER TABLE tasks ADD COLUMN weekdays INTEGER NOT NULL DEFAULT 0"
                " CHECK (weekdays BETWEEN 0 AND 127)"
            )
        connection.executescript(SCHEMA)
        if version < SCHEMA_VERSION:
            with connection:
                if version == 1:
                    self._upgrade_from_v1(connection)
                elif version == 2:
                    self._upgrade_from_v2(connection)
                if 1 <= version <= 3:
                    connection.execute(
                        "UPDATE tasks SET starred = 1 WHERE archived = 0 AND kind = 'normal'"
                    )
                if version < 4:
                    self._categorise(connection)
                    self._fill_catalogue(connection, fresh=version == 0)
                if version < 6:
                    connection.execute("UPDATE notes SET colour = 'blue' WHERE colour = 'yellow'")
                    connection.execute(
                        "UPDATE tasks SET weekdays = ? WHERE title = ? AND weekdays = 0",
                        (1 << WEEKDAY_NAMES.index("Thu"), "Sweep the floor"),
                    )
                self._ensure_journal_task(connection)
        connection.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)}")
        connection.execute("SELECT count(*) FROM tasks").fetchone()

    @staticmethod
    def _upgrade_from_v1(connection: sqlite3.Connection) -> None:
        """Version 1 had plain to-do tasks: keep the unfinished ones as catalogue items."""
        rarity = {"high": "rare", "medium": "uncommon", "low": "common"}
        for row in connection.execute("SELECT * FROM tasks_v1 WHERE status != 'done'").fetchall():
            connection.execute(
                "INSERT INTO tasks (title, rarity, skills, created_at) VALUES (?, ?, ?, ?)",
                (
                    row["title"],
                    rarity.get(row["priority"], "common"),
                    skills_to_text(suggest_skills(row["title"]) or (Skill.WISDOM,)),
                    row["created_at"],
                ),
            )
        connection.execute("DROP TABLE tasks_v1")

    @staticmethod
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
        connection.executescript("DROP TABLE xp_awards; DROP TABLE completions; DROP TABLE quests;")

    @staticmethod
    def _categorise(connection: sqlite3.Connection) -> None:
        """Give every uncategorised task a category."""
        rows = connection.execute("SELECT id, title FROM tasks WHERE category = 'other'").fetchall()
        connection.executemany(
            "UPDATE tasks SET category = ? WHERE id = ?",
            [(guess_category(row["title"]).value, row["id"]) for row in rows],
        )

    @staticmethod
    def _fill_catalogue(connection: sqlite3.Connection, *, fresh: bool) -> None:
        """Add the built-in catalogue, skipping anything already there by name.

        On a brand-new database a starter set is put straight into My tasks.
        """
        existing = {
            row[0].casefold()
            for row in connection.execute("SELECT title FROM tasks WHERE archived = 0")
        }
        stamp = now_text()
        connection.executemany(
            "INSERT INTO tasks (title, rarity, skills, created_at, category, starred)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    item.title,
                    item.rarity.value,
                    skills_to_text(item.skills),
                    stamp,
                    item.category.value,
                    int(fresh and item.starter),
                )
                for item in CATALOGUE
                if item.title.casefold() not in existing
            ],
        )

    @staticmethod
    def _ensure_journal_task(connection: sqlite3.Connection) -> None:
        """Create the automatic journal task and credit past journal days."""
        if connection.execute("SELECT 1 FROM tasks WHERE kind = 'journal'").fetchone():
            return
        cursor = connection.execute(
            "INSERT INTO tasks (title, rarity, skills, kind, created_at)"
            " VALUES (?, 'common', ?, 'journal', ?)",
            (JOURNAL_TASK_TITLE, skills_to_text(JOURNAL_SKILLS), now_text()),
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

    def close(self) -> None:
        """Close the connection (an encrypted database is already saved)."""
        try:
            self._conn.close()
        finally:
            if self._on_close is not None:
                on_close, self._on_close = self._on_close, None
                on_close()

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._conn:
            yield self._conn
        self._save()

    # ----- journal -----

    @staticmethod
    def _journal_from_row(row: sqlite3.Row) -> JournalEntry:
        return JournalEntry(
            id=row["id"],
            day=date.fromisoformat(row["entry_date"]),
            text=row["text"],
            position=row["position"],
            created=datetime.fromisoformat(row["created_at"]),
            updated=datetime.fromisoformat(row["updated_at"]),
        )

    def journal_on(self, day: date) -> list[JournalEntry]:
        """Return a day's bullets in order."""
        rows = self._conn.execute(
            "SELECT * FROM journal_entries WHERE entry_date = ? ORDER BY position, id",
            (day.isoformat(),),
        )
        return [self._journal_from_row(row) for row in rows]

    def journal_entry(self, entry_id: int) -> JournalEntry | None:
        """Return one bullet, or ``None`` if it doesn't exist."""
        row = self._conn.execute(
            "SELECT * FROM journal_entries WHERE id = ?", (entry_id,)
        ).fetchone()
        return None if row is None else self._journal_from_row(row)

    def journal_counts(self) -> dict[date, int]:
        """Return how many bullets each day has."""
        rows = self._conn.execute(
            "SELECT entry_date, count(*) FROM journal_entries GROUP BY entry_date"
        )
        return {date.fromisoformat(row[0]): int(row[1]) for row in rows}

    def position_after(self, day: date, position: float) -> float | None:
        """Return the position of the bullet following ``position`` on ``day``."""
        row = self._conn.execute(
            "SELECT min(position) FROM journal_entries WHERE entry_date = ? AND position > ?",
            (day.isoformat(), position),
        ).fetchone()
        return row[0]

    def first_position(self, day: date) -> float | None:
        """Return the position of the day's first bullet."""
        row = self._conn.execute(
            "SELECT min(position) FROM journal_entries WHERE entry_date = ?", (day.isoformat(),)
        ).fetchone()
        return row[0]

    def last_position(self, day: date) -> float | None:
        """Return the position of the day's last bullet."""
        row = self._conn.execute(
            "SELECT max(position) FROM journal_entries WHERE entry_date = ?", (day.isoformat(),)
        ).fetchone()
        return row[0]

    def insert_journal(self, day: date, text: str, position: float) -> JournalEntry:
        """Store a new bullet."""
        stamp = now_text()
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO journal_entries (entry_date, position, text, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (day.isoformat(), position, text, stamp, stamp),
            )
        entry = self.journal_entry(int(cursor.lastrowid or 0))
        assert entry is not None
        return entry

    def update_journal(self, entry_id: int, text: str) -> None:
        """Change a bullet's text."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET text = ?, updated_at = ? WHERE id = ?",
                (text, now_text(), entry_id),
            )

    def move_journal(self, entry_id: int, day: date, position: float) -> None:
        """File a bullet under another date."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE journal_entries SET entry_date = ?, position = ?, updated_at = ?"
                " WHERE id = ?",
                (day.isoformat(), position, now_text(), entry_id),
            )

    def delete_journal(self, entry_id: int) -> None:
        """Remove a bullet."""
        with self._transaction() as connection:
            connection.execute("DELETE FROM journal_entries WHERE id = ?", (entry_id,))

    # ----- tasks -----

    @staticmethod
    def _task_from_row(row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            title=row["title"],
            rarity=Rarity(row["rarity"]),
            skills=skills_from_text(row["skills"]),
            kind=TaskKind(row["kind"]),
            created=datetime.fromisoformat(row["created_at"]),
            category=Category.parse(row["category"]),
            starred=bool(row["starred"]),
            weekdays=int(row["weekdays"]) & EVERY_DAY,
        )

    def tasks(self) -> list[Task]:
        """Return every task that hasn't been deleted, oldest first."""
        rows = self._conn.execute("SELECT * FROM tasks WHERE archived = 0 ORDER BY id")
        return [self._task_from_row(row) for row in rows]

    def all_tasks(self) -> dict[int, Task]:
        """Return every task ever made, deleted ones included."""
        rows = self._conn.execute("SELECT * FROM tasks")
        return {row["id"]: self._task_from_row(row) for row in rows}

    def task(self, task_id: int) -> Task | None:
        """Return one live task, or ``None``."""
        row = self._conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND archived = 0", (task_id,)
        ).fetchone()
        return None if row is None else self._task_from_row(row)

    def journal_task(self) -> Task:
        """Return the automatic journal task."""
        row = self._conn.execute("SELECT * FROM tasks WHERE kind = 'journal' LIMIT 1").fetchone()
        if row is None:
            with self._transaction() as connection:
                self._ensure_journal_task(connection)
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE kind = 'journal' LIMIT 1"
            ).fetchone()
        return self._task_from_row(row)

    def insert_task(
        self,
        title: str,
        rarity: Rarity,
        skills: tuple[Skill, ...],
        category: Category,
        starred: bool,
        *,
        weekdays: int = 0,
    ) -> Task:
        """Store a new task."""
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks (title, rarity, skills, created_at, category, starred, weekdays)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    title,
                    rarity.value,
                    skills_to_text(skills),
                    now_text(),
                    category.value,
                    int(starred),
                    weekdays & EVERY_DAY,
                ),
            )
        task = self.task(int(cursor.lastrowid or 0))
        assert task is not None
        return task

    def save_task(self, task: Task) -> None:
        """Write a changed task back."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE tasks SET title = ?, rarity = ?, skills = ?, category = ?, starred = ?,"
                " weekdays = ? WHERE id = ?",
                (
                    task.title,
                    task.rarity.value,
                    skills_to_text(task.skills),
                    task.category.value,
                    int(task.starred),
                    task.weekdays & EVERY_DAY,
                    task.id,
                ),
            )

    def archive_task(self, task_id: int) -> None:
        """Hide a task while keeping the XP it earned."""
        with self._transaction() as connection:
            connection.execute("UPDATE tasks SET archived = 1 WHERE id = ?", (task_id,))

    # ----- logs and XP -----

    def log_days(self) -> dict[int, set[date]]:
        """Return, for each task, the days it was logged."""
        found: dict[int, set[date]] = {}
        for row in self._conn.execute("SELECT task_id, day FROM logs"):
            found.setdefault(row["task_id"], set()).add(date.fromisoformat(row["day"]))
        return found

    def set_log(self, task_id: int, day: date, awards: dict[Skill, int]) -> None:
        """Record a task as done on ``day`` with ``awards``, replacing any earlier log.

        Empty ``awards`` just removes the log.
        """
        with self._transaction() as connection:
            connection.execute(
                "DELETE FROM logs WHERE task_id = ? AND day = ?", (task_id, day.isoformat())
            )
            if not awards:
                return
            cursor = connection.execute(
                "INSERT INTO logs (task_id, day, logged_at) VALUES (?, ?, ?)",
                (task_id, day.isoformat(), now_text()),
            )
            connection.executemany(
                "INSERT INTO awards (log_id, skill, amount) VALUES (?, ?, ?)",
                [(cursor.lastrowid, skill.value, amount) for skill, amount in awards.items()],
            )

    def delete_log(self, task_id: int, day: date) -> bool:
        """Take back a log and its XP. Returns whether there was one."""
        with self._transaction() as connection:
            cursor = connection.execute(
                "DELETE FROM logs WHERE task_id = ? AND day = ?", (task_id, day.isoformat())
            )
        return cursor.rowcount > 0

    def skill_xp(self) -> dict[Skill, int]:
        """Return the total XP earned in each skill."""
        totals = dict.fromkeys(Skill, 0)
        for row in self._conn.execute(
            "SELECT skill, sum(amount) AS total FROM awards GROUP BY skill"
        ):
            totals[Skill(row["skill"])] = int(row["total"])
        return totals

    def xp_by_day(self) -> dict[date, int]:
        """Return the XP earned on each day."""
        rows = self._conn.execute(
            "SELECT l.day, sum(a.amount) FROM logs l JOIN awards a ON a.log_id = l.id"
            " GROUP BY l.day"
        )
        return {date.fromisoformat(row[0]): int(row[1]) for row in rows}

    # ----- notes -----

    @staticmethod
    def _note_from_row(row: sqlite3.Row) -> Note:
        try:
            bullets = tuple(str(item) for item in json.loads(row["body"]))
        except (ValueError, TypeError):
            bullets = ()
        return Note(
            id=row["id"],
            title=row["title"],
            bullets=bullets,
            colour=NoteColour(row["colour"]),
            created=datetime.fromisoformat(row["created_at"]),
            updated=datetime.fromisoformat(row["updated_at"]),
        )

    def notes(self) -> list[Note]:
        """Return every note, most recently changed first."""
        rows = self._conn.execute("SELECT * FROM notes ORDER BY updated_at DESC, id DESC")
        return [self._note_from_row(row) for row in rows]

    def note(self, note_id: int) -> Note | None:
        """Return one note, or ``None``."""
        row = self._conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        return None if row is None else self._note_from_row(row)

    def insert_note(self, title: str, bullets: tuple[str, ...], colour: NoteColour) -> Note:
        """Store a new note."""
        stamp = datetime.now().isoformat(timespec="microseconds")
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO notes (title, body, colour, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (title, json.dumps(list(bullets)), colour.value, stamp, stamp),
            )
        note = self.note(int(cursor.lastrowid or 0))
        assert note is not None
        return note

    def update_note(
        self, note_id: int, title: str, bullets: tuple[str, ...], colour: NoteColour
    ) -> None:
        """Change a note."""
        with self._transaction() as connection:
            connection.execute(
                "UPDATE notes SET title = ?, body = ?, colour = ?, updated_at = ? WHERE id = ?",
                (
                    title,
                    json.dumps(list(bullets)),
                    colour.value,
                    datetime.now().isoformat(timespec="microseconds"),
                    note_id,
                ),
            )

    def delete_note(self, note_id: int) -> None:
        """Remove a note."""
        with self._transaction() as connection:
            connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))

    # ----- settings -----

    def settings(self) -> dict[str, Any]:
        """Return every stored preference."""
        found: dict[str, Any] = {}
        for row in self._conn.execute("SELECT key, value FROM settings"):
            with contextlib.suppress(ValueError):
                found[row["key"]] = json.loads(row["value"])
        return found

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference."""
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )

    # ----- earlier versions -----

    def _import_legacy_json(self, json_path: Path) -> None:
        """Bring in data saved by the JSON-based version of Daybook."""
        if not json_path.is_file() or json_path.stat().st_size > MAX_LEGACY_IMPORT_BYTES:
            return
        try:
            raw = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        stamp = now_text()
        positions: dict[str, float] = {}
        rarity = {"high": "rare", "medium": "uncommon", "low": "common"}
        with self._transaction() as connection:
            for item in raw.get("entries", []):
                text = " ".join(str(item.get("text", "")).split())
                if not text or item.get("status") == "migrated":
                    continue
                day = str(item.get("day", ""))
                with contextlib.suppress(ValueError):
                    date.fromisoformat(day)
                    positions[day] = positions.get(day, 0.0) + 1
                    connection.execute(
                        "INSERT INTO journal_entries"
                        " (entry_date, position, text, created_at, updated_at)"
                        " VALUES (?, ?, ?, ?, ?)",
                        (day, positions[day], text, stamp, stamp),
                    )
            for item in raw.get("tasks", []):
                with contextlib.suppress(KeyError, TypeError):
                    if item.get("status") == "done":
                        continue
                    title = " ".join(str(item["title"]).split())
                    connection.execute(
                        "INSERT INTO tasks (title, rarity, skills, created_at) VALUES (?, ?, ?, ?)",
                        (
                            title,
                            rarity.get(str(item.get("priority")), "common"),
                            skills_to_text(suggest_skills(title) or (Skill.WISDOM,)),
                            stamp,
                        ),
                    )
            for key, value in dict(raw.get("settings", {})).items():
                connection.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (str(key), json.dumps(value)),
                )
            connection.execute(
                "DELETE FROM logs WHERE task_id IN (SELECT id FROM tasks WHERE kind = 'journal')"
            )
            connection.execute("DELETE FROM tasks WHERE kind = 'journal'")
            self._ensure_journal_task(connection)
            connection.execute("UPDATE tasks SET starred = 1 WHERE category = 'other'")
            self._categorise(connection)
        with contextlib.suppress(OSError):
            json_path.replace(json_path.with_name(LEGACY_JSON_NAME + ".imported"))
        self.notice = "Your earlier data was imported into the new database."
