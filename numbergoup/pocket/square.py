"""The phone's Town Square as plain data: its sections, which are folded, and the list's limit.

The Town Square runs, top to bottom: the Character, the Bounty Board (with Done today),
the Journal, then the widgets (:data:`SECTIONS`). Each folds to its title bar with a tap
on it, and stays folded on this phone (:data:`FOLDED_SETTING`).

The board's list shows at most :data:`LIMIT_SETTING` tasks (five at first, one of
:data:`LIMITS`; nought for every one), then a button to show the rest. Finding a task
shows every one found.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

CHARACTER, BOARD, JOURNAL, WIDGETS = "character", "board", "journal", "widgets"
SECTIONS = (CHARACTER, BOARD, JOURNAL, WIDGETS)
"""The Town Square's sections, in order."""
FOLDED_SETTING = "phone.square.folded"
"""The sections folded on this phone (settings stay on their device)."""

LIMIT_SETTING = "phone.board.limit"
"""How many tasks the board's list shows before Show all, on this phone."""
ALL = 0
LIMITS = (3, 5, 8, 12, ALL)
"""The limits to choose from; :data:`ALL` shows every task."""
DEFAULT_LIMIT = 5

Item = TypeVar("Item")


def limit_or_default(stored: object) -> int:
    """Return ``stored`` if it's one of :data:`LIMITS`, else :data:`DEFAULT_LIMIT`."""
    return stored if type(stored) is int and stored in LIMITS else DEFAULT_LIMIT


def limit_label(limit: int) -> str:
    """Return how a limit is named: its number, or All."""
    return "All" if limit == ALL else str(limit)


def within(items: Sequence[Item], limit: int) -> tuple[list[Item], int]:
    """Return the first ``limit`` of ``items`` (all of them for :data:`ALL`) and how many more."""
    if limit == ALL or len(items) <= limit:
        return list(items), 0
    return list(items[:limit]), len(items) - limit
