"""The Vaults of the Ancients in play, one for each mode: this device's own, never synced.

A vault is Magical Locks' to read and check (:mod:`magicallocks.vaultform`); here
it's only its JSON, kept by mode. The table isn't stamped, so no change to it is
sent to another device: the phone and the computer each have their own vault.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class VaultStore:
    """The vaults in play, by mode."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def form(self, mode: str) -> str | None:
        """Return the JSON of ``mode``'s vault (``None``: there's none)."""
        row = self._db.connection.execute(
            "SELECT form FROM vaults WHERE mode = ?", (mode,)
        ).fetchone()
        return str(row["form"]) if row is not None else None

    def keep(self, mode: str, form: str, at: datetime) -> None:
        """Keep ``form`` as ``mode``'s vault, in place of any before."""
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO vaults (mode, form, updated_at) VALUES (?, ?, ?)"
                " ON CONFLICT (mode) DO UPDATE"
                " SET form = excluded.form, updated_at = excluded.updated_at",
                (mode, form, at.astimezone(UTC).isoformat()),
            )

    def drop(self, mode: str) -> None:
        """Let ``mode``'s vault go (opened, or abandoned)."""
        with self._db.transaction() as connection:
            connection.execute("DELETE FROM vaults WHERE mode = ?", (mode,))
