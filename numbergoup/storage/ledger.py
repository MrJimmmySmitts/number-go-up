"""The games' ledger: entries are added, never changed (see :mod:`numbergoup.games.ledger`)."""

from __future__ import annotations

import contextlib
import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from numbergoup.domain.rarity import Rarity
from numbergoup.games.ledger import Entry

if TYPE_CHECKING:
    from numbergoup.storage.database import Database


class LedgerStore:
    """The games' ledger, and the counts coin is worked out from."""

    def __init__(self, database: Database) -> None:
        """Work with ``database``."""
        self._db = database

    def add(
        self, game: str, action: str, at: datetime, data: dict[str, Any] | None = None
    ) -> None:
        """Add an entry."""
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO ledger (game, action, data, at) VALUES (?, ?, ?, ?)",
                (game, action, json.dumps(data or {}), at.astimezone(UTC).isoformat()),
            )

    def entries(self, game: str) -> list[Entry]:
        """Return ``game``'s entries (ones that can't be read are left out)."""
        found = []
        for row in self._db.connection.execute(
            "SELECT uid, action, data, at FROM ledger WHERE game = ?", (game,)
        ):
            with contextlib.suppress(ValueError, TypeError):
                data = json.loads(row["data"])
                at = datetime.fromisoformat(row["at"])
                if isinstance(data, dict):
                    at = at if at.tzinfo else at.replace(tzinfo=UTC)
                    found.append(Entry(game, row["action"], at, data, row["uid"]))
        return found

    def tasks_done(self) -> dict[Rarity, int]:
        """Return how many times tasks of each rarity have been done (what coin is paid for)."""
        counts = dict.fromkeys(Rarity, 0)
        for rarity, count in self._db.connection.execute(
            "SELECT t.rarity, count(*) FROM logs l JOIN tasks t ON t.id = l.task_id"
            " GROUP BY t.rarity"
        ):
            with contextlib.suppress(ValueError):
                counts[Rarity(rarity)] += int(count)
        return counts
