"""The database core: opening (plain or encrypted), transactions, saving and backups.

The queries for each area live in their own store (``journal``, ``tasks``,
``logs``, ``notes``, ``settings``), which use only :attr:`Database.connection`
and :meth:`Database.transaction`.
"""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Callable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from numbergoup.domain.constants import APP_NAME, BACKUPS_KEPT, LEGACY_JSON_NAME
from numbergoup.domain.errors import UserError
from numbergoup.storage.files import restrict_permissions, write_atomically
from numbergoup.storage.legacy import import_legacy_json
from numbergoup.storage.stamps import latest_stamp, replace_device
from numbergoup.storage.upgrade import prepare

if TYPE_CHECKING:
    from sealbox.seal import Sealer

    from numbergoup.domain.clock import HybridClock


class Database:
    """The SQLite database holding journal entries, tasks, logs, XP and settings.

    Without a ``sealer`` it's an ordinary SQLite file. With one (a profile's
    encrypted database), ``path`` holds the whole database encrypted: it's
    decrypted into memory on opening and written back, encrypted, after every
    change. Backups are encrypted the same way.

    It may be used from any thread (sync runs on its own), but only one at a time.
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
        self.profile_id: str | None = None  # set by the profile store that opened it
        self._sealer = sealer
        self._on_close = on_close
        self._depth = 0  # how many transactions are open, one inside another
        self._clock: HybridClock | None = None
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
            import_legacy_json(self, path.with_name(LEGACY_JSON_NAME))

    @property
    def encrypted(self) -> bool:
        """Return whether this database is stored encrypted."""
        return self._sealer is not None

    @property
    def clock(self) -> HybridClock:
        """Return the clock that stamps this database's changes."""
        assert self._clock is not None  # set when the connection opens
        return self._clock

    def new_device(self, device: str = "") -> None:
        """Give this copy its own device id (it was copied from another device).

        ``device`` is the id the other device chose for it, if any.
        """
        self._clock = replace_device(self._conn, device)
        self._save()

    def latest_stamp(self) -> str:
        """Return the newest change stamp stored (``''`` if none)."""
        return latest_stamp(self._conn)

    def derive_key(self, salt: bytes, info: bytes) -> bytes:
        """Return a key derived from the profile's data key.

        See :meth:`~sealbox.seal.Sealer.derive`.
        """
        if self._sealer is None:
            raise UserError("Only an encrypted profile can be linked to another device.")
        return self._sealer.derive(salt, info)

    def sealed_copy(self) -> bytes:
        """Return the whole database, encrypted as it's stored."""
        if self._sealer is None:
            raise UserError("Only an encrypted profile can be linked to another device.")
        return self._sealer.seal(self.snapshot())

    @property
    def connection(self) -> sqlite3.Connection:
        """Return the connection, for reading. Change things inside :meth:`transaction`."""
        return self._conn

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Group changes: committed (and an encrypted database saved) together, or not at all.

        Transactions nest. An inner one is a savepoint, undone on its own if it fails;
        only the outermost commits and saves. So a batch (a survey answer adding sixty
        tasks) is written to disk, and an encrypted profile sealed, once, not sixty times.
        """
        if self._depth:
            yield from self._savepoint()
            return
        self._depth = 1
        try:
            with self._conn:
                if not self._conn.in_transaction:
                    self._conn.execute("BEGIN")  # so an inner savepoint can't end it early
                yield self._conn
        finally:
            self._depth = 0
        self._save()

    def _savepoint(self) -> Iterator[sqlite3.Connection]:
        """Run an inner transaction as a savepoint of the open one."""
        name = f"inner_{self._depth}"  # from a counter, never from data
        self._conn.execute(f"SAVEPOINT {name}")
        self._depth += 1
        try:
            yield self._conn
        except BaseException:
            self._conn.execute(f"ROLLBACK TO {name}")
            self._conn.execute(f"RELEASE {name}")
            raise
        else:
            self._conn.execute(f"RELEASE {name}")
        finally:
            self._depth -= 1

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

    def close(self) -> None:
        """Close the connection (an encrypted database is already saved)."""
        try:
            self._conn.close()
        finally:
            if self._on_close is not None:
                on_close, self._on_close = self._on_close, None
                on_close()

    # ----- opening -----

    def _save(self) -> None:
        """Write an encrypted database back to disk (no-op for plain files)."""
        if self._sealer is not None:
            write_atomically(self.path, self._sealer.seal(self.snapshot()))

    def _connect_sealed(self, sealer: Sealer) -> sqlite3.Connection:
        connection = sqlite3.connect(":memory:", check_same_thread=False)
        try:
            # Keep SQLite's scratch space (big sorts, temp tables) off the disk too.
            connection.execute("PRAGMA temp_store = MEMORY")
            if self.path.exists():
                plain = sealer.unseal(self.path.read_bytes())
                connection.deserialize(plain)
            self._clock = prepare(connection)
        except sqlite3.DatabaseError as error:
            connection.close()
            raise UserError("This profile's data is damaged and couldn't be opened.") from error
        except BaseException:
            connection.close()
            raise
        return connection

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, check_same_thread=False)
        try:
            self._clock = prepare(connection)
        except BaseException:
            # Close before re-raising so the file isn't left locked (Windows
            # refuses to rename a file that still has an open handle).
            connection.close()
            raise
        return connection
