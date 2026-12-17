"""Folding panels (the accordion): which are folded, and where the panels go when some are.

A folded panel shows only its title bar. Each device keeps its own folds in a setting
(:data:`FOLDED_SETTING` on the desktop; the phone has its own), stored as a list of
panel keys and read back with care (:func:`folded_of`), since a setting can hold anything.

On the desktop's grid a folded panel shrinks to its title bar and the panels below it, in
the columns it covers, move up by what it gave back (:func:`fold_places`). Nothing moves
sideways, an empty cell stays empty, and with nothing folded every panel is where its
cells are. A panel covering several columns rises only as far as the least-raised of them,
so it never runs into one above it.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass

from numbergoup.square.layout import Layout

FOLDED_SETTING = "square.folded"
"""The desktop's folded panels (it stays on the desktop, as screen settings do)."""
MOST_FOLDS = 32
"""More keys than this in a stored setting is damage: it reads as nothing folded."""
LONGEST_KEY = 40


def folded_of(stored: object, known: Collection[str]) -> frozenset[str]:
    """Return the folded keys in ``stored`` that are in ``known`` (anything else: none)."""
    if not isinstance(stored, list) or len(stored) > MOST_FOLDS:
        return frozenset()
    return frozenset(
        key for key in stored if isinstance(key, str) and len(key) <= LONGEST_KEY and key in known
    )


def to_stored(folded: Iterable[str]) -> list[str]:
    """Return ``folded`` as it is stored: its keys, sorted."""
    return sorted(set(folded))


def toggled(folded: frozenset[str], key: str) -> frozenset[str]:
    """Return ``folded`` with ``key`` folded if it wasn't, or unfolded if it was."""
    return folded - {key} if key in folded else folded | {key}


@dataclass(frozen=True)
class Place:
    """Where a panel goes on the grid, up and down: its top and its height, in pixels."""

    top: int
    height: int

    @property
    def bottom(self) -> int:
        """Return the pixel row just below it."""
        return self.top + self.height


def fold_places(
    layout: Layout,
    folded: Collection[str],
    *,
    row_height: int,
    spacing: int,
    folded_height: Callable[[str], int],
) -> dict[str, Place]:
    """Return each placed panel's :class:`Place`, the ``folded`` ones shrunk.

    Rows are ``row_height`` pixels tall with ``spacing`` between them; a folded panel
    is ``folded_height(name)`` tall (its title bar). Panels are gone through in reading
    order, so every one above a panel has risen before it does.
    """
    step = row_height + spacing
    risen = [0] * layout.columns  # how far each column's panels have risen so far
    places: dict[str, Place] = {}
    for placement in sorted(layout, key=lambda p: (p.row, p.column)):
        columns = range(placement.column, placement.column + placement.size.columns)
        rise = min(risen[column] for column in columns)
        rows = placement.size.rows
        full = rows * row_height + (rows - 1) * spacing
        height = min(folded_height(placement.name), full) if placement.name in folded else full
        places[placement.name] = Place(placement.row * step - rise, height)
        for column in columns:
            risen[column] = rise + full - height
    return places
