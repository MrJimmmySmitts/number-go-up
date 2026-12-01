"""Stored preferences, as JSON values by key."""

from __future__ import annotations

import contextlib
import json
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class SettingsStore:
    """Stored preferences, as JSON values by key."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def settings(self) -> dict[str, Any]:
        """Return every stored preference."""
        found: dict[str, Any] = {}
        for row in self._db.connection.execute("SELECT key, value FROM settings"):
            with contextlib.suppress(ValueError):
                found[row["key"]] = json.loads(row["value"])
        return found

    def set_setting(self, key: str, value: Any) -> None:
        """Store a preference."""
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )
