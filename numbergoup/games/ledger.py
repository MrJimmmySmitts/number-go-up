"""The games' ledger: everything done in a game, one entry per action, never changed.

Games add entries (a game finished, a prize box opened, a Greenhouse action)
and work their state out from them. Entries are only ever added, so two
devices' ledgers merge by putting them together.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True)
class Entry:
    """One thing done in a game, at a moment (UTC)."""

    game: str
    action: str
    at: datetime
    data: dict[str, Any] = field(default_factory=dict)
    uid: str = ""

    @property
    def order(self) -> tuple[datetime, str]:
        """Return a sort key that every device agrees on."""
        return self.at, self.uid


def utc_now() -> datetime:
    """Return the time now, in UTC."""
    return datetime.now(UTC)
