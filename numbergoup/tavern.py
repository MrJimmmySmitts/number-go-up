"""The Tavern's layout: which panels show, where, and how big (no toolkit).

The Tavern is the full-screen home page. Below its title bar is a grid of
:data:`COLUMNS` by :data:`ROWS` cells; each panel covers a block of cells given
by one of the named :class:`Size` values, and panels never overlap. A panel may
only take the sizes its :class:`PanelKind` allows (a gallery of task cards
needs more room than the journal does). Empty cells are allowed.

A :class:`Layout` is a value: :func:`move` and :func:`resize` return a new one,
or raise :class:`LayoutError` saying why it can't be done. Layouts are stored
as JSON with :meth:`Layout.to_text` and read back with :func:`parse`.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from enum import Enum

COLUMNS = 4
ROWS = 6
FORMAT = 1


class LayoutError(ValueError):
    """A layout change that can't be made, with a reason to show."""


class Size(Enum):
    """A panel's size, in grid cells: (label, columns, rows)."""

    BANNER = ("Banner", 4, 1)
    HALF_BANNER = ("Half banner", 2, 1)
    TILE = ("Tile", 1, 2)
    WIDE = ("Wide", 2, 2)
    LARGE = ("Large", 2, 3)
    COLUMN = ("Column", 1, 5)
    HALF = ("Half", 2, 5)
    FULL = ("Full", 4, 5)

    def __init__(self, label: str, columns: int, rows: int) -> None:
        self.label = label
        self.columns = columns
        self.rows = rows

    @property
    def key(self) -> str:
        """Return the name stored for this size."""
        return self.name.lower()


class PanelKind(Enum):
    """A kind of panel, with the sizes it can take (smallest first)."""

    STATS = ("stats", "Character", (Size.HALF_BANNER, Size.BANNER))
    DAILY = ("daily", "Daily tasks", (Size.WIDE, Size.LARGE, Size.HALF, Size.FULL))
    DUTIES = (
        "duties",
        "Weekly duties",
        (Size.HALF_BANNER, Size.TILE, Size.WIDE, Size.BANNER, Size.LARGE),
    )
    CHALLENGES = (
        "challenges",
        "Challenges",
        (Size.HALF_BANNER, Size.WIDE, Size.BANNER, Size.LARGE),
    )
    JOURNAL = (
        "journal",
        "Bullet journal",
        (Size.TILE, Size.WIDE, Size.LARGE, Size.COLUMN, Size.HALF, Size.FULL),
    )
    NOTES = ("notes", "Notes", (Size.WIDE, Size.LARGE, Size.HALF, Size.FULL))

    def __init__(self, key: str, label: str, sizes: tuple[Size, ...]) -> None:
        self.key = key
        self.label = label
        self.sizes = sizes

    @classmethod
    def from_key(cls, key: str) -> PanelKind:
        """Return the kind stored as ``key`` (``ValueError`` if there's none)."""
        for kind in cls:
            if kind.key == key:
                return kind
        raise ValueError(f"no panel called {key!r}")


@dataclass(frozen=True)
class Placement:
    """One panel: its top-left cell and its size."""

    kind: PanelKind
    column: int
    row: int
    size: Size

    def cells(self) -> Iterator[tuple[int, int]]:
        """Yield the (column, row) cells it covers."""
        for row in range(self.row, self.row + self.size.rows):
            for column in range(self.column, self.column + self.size.columns):
                yield column, row

    @property
    def fits_grid(self) -> bool:
        """Return whether it lies inside the grid."""
        return (
            self.column >= 0
            and self.row >= 0
            and self.column + self.size.columns <= COLUMNS
            and self.row + self.size.rows <= ROWS
        )


@dataclass(frozen=True)
class Layout:
    """Where each shown panel is. Build with :func:`make` to have it checked."""

    placements: tuple[Placement, ...]

    def __iter__(self) -> Iterator[Placement]:
        return iter(self.placements)

    def get(self, kind: PanelKind) -> Placement | None:
        """Return where ``kind`` is, or ``None`` if it isn't shown."""
        return next((p for p in self.placements if p.kind is kind), None)

    def at(self, column: int, row: int) -> Placement | None:
        """Return the panel covering a cell, if any."""
        return next((p for p in self.placements if (column, row) in set(p.cells())), None)

    def to_text(self) -> str:
        """Return the layout as JSON, for the profile's settings."""
        panels = [
            {"panel": p.kind.key, "column": p.column, "row": p.row, "size": p.size.key}
            for p in self.placements
        ]
        return json.dumps({"format": FORMAT, "panels": panels}, separators=(",", ":"))


def make(placements: Iterable[Placement]) -> Layout:
    """Return a layout of ``placements``, or raise :class:`LayoutError` if it's not valid."""
    placements = tuple(placements)
    taken: dict[tuple[int, int], PanelKind] = {}
    seen: set[PanelKind] = set()
    for placement in placements:
        kind = placement.kind
        if kind in seen:
            raise LayoutError(f"{kind.label} is shown twice.")
        seen.add(kind)
        if placement.size not in kind.sizes:
            raise LayoutError(f"{kind.label} can't be {placement.size.label}.")
        if not placement.fits_grid:
            raise LayoutError(f"{kind.label} doesn't fit there.")
        for cell in placement.cells():
            if cell in taken:
                raise LayoutError(f"{kind.label} would cover {taken[cell].label}.")
            taken[cell] = kind
    return Layout(placements)


DEFAULT = make(
    (
        Placement(PanelKind.STATS, 0, 0, Size.BANNER),
        Placement(PanelKind.DAILY, 0, 1, Size.WIDE),
        Placement(PanelKind.DUTIES, 0, 3, Size.HALF_BANNER),
        Placement(PanelKind.CHALLENGES, 0, 4, Size.WIDE),
        Placement(PanelKind.JOURNAL, 2, 1, Size.LARGE),
        Placement(PanelKind.NOTES, 2, 4, Size.WIDE),
    )
)
"""The layout a new profile starts with (as the window looked before the Tavern)."""


def parse(text: object) -> Layout:
    """Read a stored layout; anything missing or broken gives :data:`DEFAULT`."""
    if not isinstance(text, str) or not text:
        return DEFAULT
    try:
        data = json.loads(text)
        if data.get("format") != FORMAT:
            return DEFAULT
        return make(
            Placement(
                PanelKind.from_key(item["panel"]),
                int(item["column"]),
                int(item["row"]),
                Size[str(item["size"]).upper()],
            )
            for item in data["panels"]
        )
    except (ValueError, KeyError, TypeError, AttributeError):
        return DEFAULT


def _placed(layout: Layout, kind: PanelKind) -> Placement:
    placement = layout.get(kind)
    if placement is None:
        raise LayoutError(f"{kind.label} isn't in the Tavern.")
    return placement


def _swap(layout: Layout, changed: dict[PanelKind, Placement]) -> Layout:
    return make(changed.get(p.kind, p) for p in layout)


def move(layout: Layout, kind: PanelKind, column: int, row: int) -> Layout:
    """Move ``kind`` so its top-left is at (``column``, ``row``).

    It's kept inside the grid. If it lands on one other panel, the two swap
    places when each fits where the other was.
    """
    moving = _placed(layout, kind)
    column = min(max(column, 0), COLUMNS - moving.size.columns)
    row = min(max(row, 0), ROWS - moving.size.rows)
    moved = replace(moving, column=column, row=row)
    if moved == moving:
        return layout
    covered = {layout.at(*cell) for cell in moved.cells()} - {None, moving}
    if not covered:
        return _swap(layout, {kind: moved})
    if len(covered) == 1:
        other = covered.pop()
        assert other is not None
        try:
            return _swap(
                layout,
                {
                    kind: replace(moving, column=other.column, row=other.row),
                    other.kind: replace(other, column=moving.column, row=moving.row),
                },
            )
        except LayoutError:
            pass
    raise LayoutError(f"There's no room for {kind.label} there.")


def resize(layout: Layout, kind: PanelKind, size: Size) -> Layout:
    """Give ``kind`` a new size, kept inside the grid from the same top-left if it can be."""
    current = _placed(layout, kind)
    if size not in kind.sizes:
        raise LayoutError(f"{kind.label} can't be {size.label}.")
    column = min(current.column, COLUMNS - size.columns)
    row = min(current.row, ROWS - size.rows)
    try:
        return _swap(layout, {kind: replace(current, column=column, row=row, size=size)})
    except LayoutError:
        raise LayoutError(f"There's no room to make {kind.label} {size.label}.") from None


def sizes_that_fit(layout: Layout, kind: PanelKind) -> list[Size]:
    """Return the sizes ``kind`` could be changed to without moving anything else."""
    fitting = []
    for size in kind.sizes:
        try:
            resize(layout, kind, size)
        except LayoutError:
            continue
        fitting.append(size)
    return fitting


def nearest_size(kind: PanelKind, columns: int, rows: int) -> Size:
    """Return the size ``kind`` may take that's closest to ``columns`` by ``rows`` cells.

    Used when a panel's corner is dragged: it snaps to an allowed size. Ties go
    to the smaller size.
    """
    return min(
        kind.sizes,
        key=lambda size: (
            abs(size.columns - columns) + abs(size.rows - rows),
            size.columns * size.rows,
        ),
    )
