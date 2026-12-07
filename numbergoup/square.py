"""The Town Square's layout: which panels show, where, and how big (no toolkit).

The Town Square is the full-screen home page. Below its title bar is a grid
:data:`COLUMNS` cells wide; :data:`VISIBLE_ROWS` rows fill the screen and the
grid can grow downwards (the Town Square then scrolls) up to :data:`MAX_ROWS`. Each
panel covers a block of cells given by its :class:`Size`; every panel can take
every size, and panels never overlap. Empty cells are allowed.

Moving a panel puts it where it's dropped, keeping its size. The panel it was
dropped on (if any) goes to where the moved one was, and anything still in the
way is pushed down until it fits. Resizing pushes things down the same way.
Once panels reach below the screen, rows left wholly empty are closed up, so
the Town Square never scrolls past nothing.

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
VISIBLE_ROWS = 4
MAX_ROWS = 12
FORMAT = 2  # 1 was the 4 x 6 grid with eight sizes; such layouts read as the default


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
    """A kind of panel the Town Square can show."""

    STATS = ("stats", "Character")
    DAILY = ("daily", "Daily tasks")
    DUTIES = ("duties", "Weekly duties")
    CHALLENGES = ("challenges", "Challenges")
    JOURNAL = ("journal", "Bullet journal")
    NOTES = ("notes", "Notes")
    QUESTS = ("taproom", "Side Quests")  # stored by its name from when it was the Taproom
    ROUTINE = ("routine", "Add tasks")

    def __init__(self, key: str, label: str) -> None:
        """Unpack the member's value into named attributes."""
        self.key = key
        self.label = label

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
    """Where each shown panel is. Build with :func:`make` to have it checked."""

    placements: tuple[Placement, ...]

    def __iter__(self) -> Iterator[Placement]:
        """Go through the placements in order."""
        return iter(self.placements)

    def get(self, kind: PanelKind) -> Placement | None:
        """Return where ``kind`` is, or ``None`` if it isn't shown."""
        return next((p for p in self.placements if p.kind is kind), None)

    def at(self, column: int, row: int) -> Placement | None:
        """Return the panel covering a cell, if any."""
        return next((p for p in self.placements if (column, row) in set(p.cells())), None)

    @property
    def rows(self) -> int:
        """Return how many rows the panels reach down to (at least :data:`VISIBLE_ROWS`)."""
        return max([VISIBLE_ROWS, *(p.bottom for p in self.placements)])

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
    seen: set[PanelKind] = set()
    for index, placement in enumerate(placements):
        kind = placement.kind
        if kind in seen:
            raise LayoutError(f"{kind.label} is shown twice.")
        seen.add(kind)
        if not placement.fits_grid:
            raise LayoutError(f"{kind.label} doesn't fit there.")
        for other in placements[:index]:
            if placement.overlaps(other):
                raise LayoutError(f"{kind.label} would cover {other.kind.label}.")
    return Layout(placements)


DEFAULT = make(
    (
        Placement(PanelKind.STATS, 0, 0, Size.WIDE),
        Placement(PanelKind.QUESTS, 2, 0, Size.SMALL),
        Placement(PanelKind.ROUTINE, 3, 0, Size.SMALL),
        Placement(PanelKind.DAILY, 0, 1, Size.SQUARE),
        Placement(PanelKind.JOURNAL, 2, 1, Size.WIDE),
        Placement(PanelKind.NOTES, 2, 2, Size.WIDE),
        Placement(PanelKind.DUTIES, 0, 3, Size.WIDE),
        Placement(PanelKind.CHALLENGES, 2, 3, Size.WIDE),
    )
)
"""The layout a new profile starts with: everything on one screen."""


def with_every_panel(layout: Layout) -> Layout:
    """Return ``layout`` with any panel it lacks (one added since it was saved) put in.

    Each goes in the first free space it fits as :attr:`Size.WIDE`, or below everything.
    """
    placements = list(layout)
    for kind in PanelKind:
        if layout.get(kind) is not None:
            continue
        spots = (
            Placement(kind, column, row, Size.WIDE)
            for row in range(MAX_ROWS)
            for column in range(COLUMNS - Size.WIDE.columns + 1)
        )
        spot = next(
            (
                spot
                for spot in spots
                if spot.fits_grid and not any(spot.overlaps(other) for other in placements)
            ),
            None,
        )
        if spot is not None:
            placements.append(spot)
    return make(placements)


def parse(text: object) -> Layout:
    """Read a stored layout; anything missing, broken or of an older format gives :data:`DEFAULT`.

    A panel added since the layout was saved is put in (see :func:`with_every_panel`).
    """
    if not isinstance(text, str) or not text:
        return DEFAULT
    try:
        data = json.loads(text)
        if data.get("format") != FORMAT:
            return DEFAULT
        return with_every_panel(
            make(
                Placement(
                    PanelKind.from_key(item["panel"]),
                    int(item["column"]),
                    int(item["row"]),
                    Size[str(item["size"]).upper()],
                )
                for item in data["panels"]
            )
        )
    except (ValueError, KeyError, TypeError, AttributeError):
        return DEFAULT


def _placed(layout: Layout, kind: PanelKind) -> Placement:
    placement = layout.get(kind)
    if placement is None:
        raise LayoutError(f"{kind.label} isn't in the Town Square.")
    return placement


def _inside(placement: Placement, column: int, row: int, size: Size | None = None) -> Placement:
    """Return ``placement`` at (``column``, ``row``) with ``size``, kept inside the grid."""
    size = size or placement.size
    column = min(max(column, 0), COLUMNS - size.columns)
    row = min(max(row, 0), MAX_ROWS - size.rows)
    return replace(placement, column=column, row=row, size=size)


def _settle(fixed: list[Placement], rest: Iterable[Placement]) -> Layout:
    """Keep ``fixed`` where they are; push each of ``rest`` down until it overlaps nothing."""
    placed = list(fixed)
    for placement in rest:
        current = placement
        while any(current.overlaps(other) for other in placed):
            current = replace(current, row=current.row + 1)
        if not current.fits_grid:
            raise LayoutError(f"There's no room left in the square for {placement.kind.label}.")
        placed.append(current)
    return make(_close_gaps(placed))


def _close_gaps(placements: list[Placement]) -> list[Placement]:
    """Close up rows no panel covers, while the panels reach below the screen."""
    row = 0
    while (
        row < max(p.bottom for p in placements)
        and max(p.bottom for p in placements) > VISIBLE_ROWS
    ):
        if any(p.row <= row < p.bottom for p in placements):
            row += 1
        else:
            placements = [replace(p, row=p.row - 1) if p.row > row else p for p in placements]
    return placements


def _in_order(placements: Iterable[Placement]) -> list[Placement]:
    return sorted(placements, key=lambda p: (p.row, p.column))


def move(layout: Layout, kind: PanelKind, column: int, row: int) -> Layout:
    """Move ``kind`` so its top-left is at (``column``, ``row``), keeping its size.

    The panel covering that cell, if any, takes the moved one's old place
    (keeping its own size); anything else in the way is pushed down.
    """
    moving = _placed(layout, kind)
    moved = _inside(moving, column, row)
    if moved == moving:
        return layout
    swapped = layout.at(moved.column, moved.row)
    first: list[Placement] = []
    if swapped is not None and swapped is not moving:
        first = [_inside(swapped, moving.column, moving.row)]
    rest = [p for p in layout if p.kind is not kind and (not first or p is not swapped)]
    return _settle([moved], first + _in_order(rest))


def resize(layout: Layout, kind: PanelKind, size: Size) -> Layout:
    """Give ``kind`` a new size from the same top-left (kept inside the grid's sides).

    Anything it now covers is pushed down.
    """
    current = _placed(layout, kind)
    if size not in kind.sizes:
        raise LayoutError(f"{kind.label} can't be {size.label}.")
    resized = _inside(current, current.column, current.row, size)
    if resized == current:
        return layout
    return _settle([resized], _in_order(p for p in layout if p.kind is not kind))


def sizes_that_fit(layout: Layout, kind: PanelKind) -> list[Size]:
    """Return the sizes ``kind`` could be changed to (pushing others down if need be)."""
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

    Used when a panel's corner is dragged: it snaps to a size. Ties go to the
    smaller size.
    """
    return min(
        kind.sizes,
        key=lambda size: (
            abs(size.columns - columns) + abs(size.rows - rows),
            size.columns * size.rows,
        ),
    )
