"""The Town Square's layout as values: sizes, kinds of panel, placements, and the default.

Below the title bar is a grid :data:`COLUMNS` cells wide; :data:`VISIBLE_ROWS`
rows fill the screen and the grid can grow downwards (the square then scrolls)
up to :data:`MAX_ROWS`. Each panel covers a block of cells given by its
:class:`Size`; every panel can take every size, and panels never overlap. Empty
cells are allowed.

Each placed panel has a :attr:`Placement.name`, unique in the layout, so a kind
that's :attr:`~PanelKind.repeatable` (such as the Adventurer's Board) can be
placed more than once, each copy keeping its own settings under its name.

A :class:`Layout` is a value; build one with :func:`make` to have it checked.
:mod:`numbergoup.square.arrange` changes layouts and :mod:`numbergoup.square.stored`
stores them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum

COLUMNS = 4
VISIBLE_ROWS = 4
MAX_ROWS = 12
NAME = re.compile(r"[a-z][a-z0-9-]{0,23}")
"""What a placed panel's name may be: short, lower case, digits and hyphens."""


class LayoutError(ValueError):
    """A layout change that can't be made, with a reason to show."""


class Size(Enum):
    """A panel's size, in grid cells: (name, columns, rows)."""

    SMALL = ("Small", 1, 1)
    WIDE = ("Wide", 2, 1)
    LONG = ("Long", 1, 2)
    BANNER = ("Banner", 4, 1)
    SQUARE = ("Square", 2, 2)

    def __init__(self, label: str, columns: int, rows: int) -> None:
        """Unpack the member's value into named attributes."""
        self.label = label
        self.columns = columns
        self.rows = rows

    @property
    def key(self) -> str:
        """Return the name stored for this size."""
        return self.name.lower()

    @property
    def dimensions(self) -> str:
        """Return the size as columns by rows, such as 2 by 1 (written with a times sign)."""
        return f"{self.columns}×{self.rows}"

    @property
    def short(self) -> bool:
        """Return whether it's one row tall (panels show a compact version)."""
        return self.rows == 1

    @property
    def narrow(self) -> bool:
        """Return whether it's one column wide (panels show a compact version)."""
        return self.columns == 1


class PanelKind(Enum):
    """A kind of panel the Town Square can show: (stored key, name, can it be placed again)."""

    STATS = ("stats", "Character", False)
    BOARD = ("board", "Adventurer's Board", True)
    JOURNAL = ("journal", "Bullet journal", False)
    NOTES = ("notes", "Notes", False)
    QUESTS = ("taproom", "Side Quests", True)  # stored by its name from when it was the Taproom
    ROUTINE = ("routine", "Add tasks", False)
    CALENDAR = ("calendar", "Calendar", False)
    BUDGET = ("budget", "Coffers", False)
    QUEST_BOARD = ("quest-board", "Quest Board", False)

    def __init__(self, key: str, label: str, repeatable: bool) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label
        self.repeatable = repeatable

    @property
    def sizes(self) -> tuple[Size, ...]:
        """Return the sizes it can take (all of them), smallest first."""
        return tuple(Size)

    @classmethod
    def from_key(cls, key: str) -> PanelKind:
        """Return the kind stored as ``key`` (``ValueError`` if there's none)."""
        for kind in cls:
            if kind.key == key:
                return kind
        raise ValueError(f"no panel called {key!r}")


@dataclass(frozen=True)
class Placement:
    """One placed panel: its kind, its top-left cell, its size and its name.

    The name is unique in a layout; the first panel of a kind is usually named
    by the kind's key.
    """

    kind: PanelKind
    column: int
    row: int
    size: Size
    name: str = ""

    def __post_init__(self) -> None:
        """Name it after its kind if no name is given."""
        if not self.name:
            object.__setattr__(self, "name", self.kind.key)

    def cells(self) -> Iterator[tuple[int, int]]:
        """Yield the (column, row) cells it covers."""
        for row in range(self.row, self.row + self.size.rows):
            for column in range(self.column, self.column + self.size.columns):
                yield column, row

    @property
    def bottom(self) -> int:
        """Return the row just below it."""
        return self.row + self.size.rows

    def overlaps(self, other: Placement) -> bool:
        """Return whether it shares a cell with ``other``."""
        return (
            self.column < other.column + other.size.columns
            and other.column < self.column + self.size.columns
            and self.row < other.bottom
            and other.row < self.bottom
        )

    @property
    def fits_grid(self) -> bool:
        """Return whether it lies inside the grid."""
        return (
            self.column >= 0
            and self.row >= 0
            and self.column + self.size.columns <= COLUMNS
            and self.bottom <= MAX_ROWS
        )


@dataclass(frozen=True)
class Layout:
    """Where each placed panel is. Build with :func:`make` to have it checked."""

    placements: tuple[Placement, ...]

    def __iter__(self) -> Iterator[Placement]:
        """Go through the placements in order."""
        return iter(self.placements)

    def get(self, name: str) -> Placement | None:
        """Return the panel placed as ``name``, or ``None`` if there's none."""
        return next((p for p in self.placements if p.name == name), None)

    def of_kind(self, kind: PanelKind) -> list[Placement]:
        """Return every panel of ``kind``, in the order they were placed."""
        return [p for p in self.placements if p.kind is kind]

    def at(self, column: int, row: int) -> Placement | None:
        """Return the panel covering a cell, if any."""
        return next((p for p in self.placements if (column, row) in set(p.cells())), None)

    @property
    def rows(self) -> int:
        """Return how many rows the panels reach down to (at least :data:`VISIBLE_ROWS`)."""
        return max([VISIBLE_ROWS, *(p.bottom for p in self.placements)])


def make(placements: Iterable[Placement]) -> Layout:
    """Return a layout of ``placements``, or raise :class:`LayoutError` if it's not valid.

    Each needs a good, unique name and a place inside the grid, overlapping no
    other. A kind that isn't repeatable is named by its key, so, names being
    unique, it can't be placed twice.
    """
    placements = tuple(placements)
    names: set[str] = set()
    for index, placement in enumerate(placements):
        kind = placement.kind
        if not NAME.fullmatch(placement.name) or placement.name in names:
            raise LayoutError(f"{kind.label} needs a name of its own.")
        if not kind.repeatable and placement.name != kind.key:
            raise LayoutError(f"{kind.label} goes by its own name.")
        names.add(placement.name)
        if not placement.fits_grid:
            raise LayoutError(f"{kind.label} doesn't fit there.")
        for other in placements[:index]:
            if placement.overlaps(other):
                raise LayoutError(f"{kind.label} would cover {other.kind.label}.")
    return Layout(placements)


SET_ASIDE: frozenset[PanelKind] = frozenset()
"""Kinds set aside for now: never placed, and taken out of saved layouts.

Their data and syncing go on; take a kind out of here to bring its panel back.
"""

DEFAULT = make(
    (
        Placement(PanelKind.STATS, 0, 0, Size.WIDE),
        Placement(PanelKind.ROUTINE, 2, 0, Size.WIDE),
        Placement(PanelKind.BOARD, 0, 1, Size.SQUARE),
        Placement(PanelKind.JOURNAL, 2, 1, Size.SQUARE),
        Placement(PanelKind.NOTES, 0, 3, Size.WIDE),
        Placement(PanelKind.QUESTS, 2, 3, Size.WIDE),
        Placement(PanelKind.CALENDAR, 0, 4, Size.WIDE),
        Placement(PanelKind.BUDGET, 2, 4, Size.WIDE),
        Placement(PanelKind.QUEST_BOARD, 0, 5, Size.WIDE),
    )
)
"""The layout a new profile starts with: one board for all tasks; the Calendar, Coffers and
Quest Board below."""
