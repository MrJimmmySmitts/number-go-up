"""Changing the Town Square's layout: moving, resizing, adding and removing panels (no toolkit).

Moving a panel puts it where it's dropped, keeping its size. The panel it was
dropped on (if any) goes to where the moved one was, and anything still in the
way is pushed down until it fits. Resizing pushes things down the same way.
Once panels reach below the screen, rows left wholly empty are closed up, so
the square never scrolls past nothing.

Any panel can be taken away (:func:`remove`) and put back (:func:`add`), in the
first free space; none is ever placed twice.

Each change keeps to the layout's own grid: four columns, or two for a narrow window
(:data:`~numbergoup.square.layout.NARROW_COLUMNS`), where a panel can't be wider than
two. A narrow window's first layout is the wide one poured into two columns
(:func:`reflow`).

Every change returns a new :class:`~numbergoup.square.layout.Layout`, or raises
:class:`~numbergoup.square.layout.LayoutError` saying why it can't be done.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from numbergoup.square.layout import (
    COLUMNS,
    DEFAULT,
    MAX_ROWS,
    SET_ASIDE,
    VISIBLE_ROWS,
    Layout,
    LayoutError,
    PanelKind,
    Placement,
    Size,
    make,
)


def _placed(layout: Layout, name: str) -> Placement:
    placement = layout.get(name)
    if placement is None:
        raise LayoutError("That panel isn't in the Town Square.")
    return placement


def _inside(
    placement: Placement, column: int, row: int, columns: int, size: Size | None = None
) -> Placement:
    """Return ``placement`` at (``column``, ``row``) with ``size``, inside ``columns``."""
    size = size or placement.size
    column = min(max(column, 0), columns - size.columns)
    row = min(max(row, 0), MAX_ROWS - size.rows)
    return replace(placement, column=column, row=row, size=size)


def _settle(fixed: list[Placement], rest: Iterable[Placement], columns: int) -> Layout:
    """Keep ``fixed`` where they are; push each of ``rest`` down until it overlaps nothing."""
    placed = list(fixed)
    for placement in rest:
        current = placement
        while any(current.overlaps(other) for other in placed):
            current = replace(current, row=current.row + 1)
        if not current.fits(columns):
            raise LayoutError(f"There's no room left in the square for {placement.kind.label}.")
        placed.append(current)
    return make(_close_gaps(placed), columns)


def _close_gaps(placements: list[Placement]) -> list[Placement]:
    """Close up rows no panel covers, while the panels reach below the screen."""
    row = 0
    while (
        placements
        and row < max(p.bottom for p in placements)
        and max(p.bottom for p in placements) > VISIBLE_ROWS
    ):
        if any(p.row <= row < p.bottom for p in placements):
            row += 1
        else:
            placements = [replace(p, row=p.row - 1) if p.row > row else p for p in placements]
    return placements


def _in_order(placements: Iterable[Placement]) -> list[Placement]:
    return sorted(placements, key=lambda p: (p.row, p.column))


def _free_spot(
    placements: list[Placement], kind: PanelKind, columns: int, size: Size = Size.WIDE
) -> Placement | None:
    """Return the first free space a panel of ``size`` fits, if there's one."""
    spots = (
        Placement(kind, column, row, size)
        for row in range(MAX_ROWS)
        for column in range(columns - size.columns + 1)
    )
    return next(
        (
            spot
            for spot in spots
            if spot.fits(columns) and not any(spot.overlaps(other) for other in placements)
        ),
        None,
    )


def _narrowed(size: Size, columns: int) -> Size:
    """Return ``size``, or the widest size its height that fits ``columns`` (a banner: wide)."""
    if size.columns <= columns:
        return size
    fitting = [s for s in Size if s.columns <= columns and s.rows == size.rows]
    return max(fitting, key=lambda s: s.columns, default=Size.SMALL)


def reflow(layout: Layout, columns: int) -> Layout:
    """Return ``layout``'s panels poured into a grid ``columns`` wide, in reading order.

    Each keeps its size where it fits (a banner becomes wide) and takes the first free
    space for it, so the panels keep their order: what was on top stays on top.
    """
    placements: list[Placement] = []
    for placement in _in_order(layout):
        size = _narrowed(placement.size, columns)
        spot = _free_spot(placements, placement.kind, columns, size)
        if spot is not None:
            placements.append(spot)
    return make(placements, columns)


def default_for(columns: int) -> Layout:
    """Return a new profile's layout for a grid ``columns`` wide."""
    return DEFAULT if columns == DEFAULT.columns else reflow(DEFAULT, columns)


def with_every_panel(layout: Layout, seen: frozenset[PanelKind] = frozenset()) -> Layout:
    """Return ``layout`` with any kind it lacks that isn't in ``seen`` put in.

    ``seen`` is the kinds there were when the layout was saved: one missing from
    the layout was taken away, and stays away; one not seen is new since, and
    is put in, in the first free space it fits as :attr:`Size.WIDE` (left out
    if there's no room). Kinds in :data:`~numbergoup.square.layout.SET_ASIDE`
    are taken out instead, leaving their cells empty.
    """
    placements = [p for p in layout if p.kind not in SET_ASIDE]
    for kind in PanelKind:
        if kind in SET_ASIDE or kind in seen or layout.of_kind(kind):
            continue
        spot = _free_spot(placements, kind, layout.columns)
        if spot is not None:
            placements.append(spot)
    return make(placements, layout.columns)


def add(layout: Layout, kind: PanelKind) -> Layout:
    """Put the panel ``kind`` back, in the first free space (:attr:`Size.WIDE`)."""
    if kind in SET_ASIDE:
        raise LayoutError(f"{kind.label} is set aside for now.")
    if layout.of_kind(kind):
        raise LayoutError(f"{kind.label} can only be shown once.")
    placements = list(layout)
    spot = _free_spot(placements, kind, layout.columns)
    if spot is None:
        raise LayoutError(f"There's no room left in the square for {kind.label}.")
    return make([*placements, spot], layout.columns)


def remove(layout: Layout, name: str) -> Layout:
    """Take away the panel placed as ``name`` (Add panel puts it back)."""
    _placed(layout, name)
    return make(_close_gaps([p for p in layout if p.name != name]), layout.columns)


def move(layout: Layout, name: str, column: int, row: int) -> Layout:
    """Move the panel ``name`` so its top-left is at (``column``, ``row``), keeping its size.

    The panel covering that cell, if any, takes the moved one's old place
    (keeping its own size); anything else in the way is pushed down.
    """
    moving = _placed(layout, name)
    moved = _inside(moving, column, row, layout.columns)
    if moved == moving:
        return layout
    swapped = layout.at(moved.column, moved.row)
    first: list[Placement] = []
    if swapped is not None and swapped is not moving:
        first = [_inside(swapped, moving.column, moving.row, layout.columns)]
    rest = [p for p in layout if p.name != name and (not first or p is not swapped)]
    return _settle([moved], first + _in_order(rest), layout.columns)


def resize(layout: Layout, name: str, size: Size) -> Layout:
    """Give the panel ``name`` a new size from the same top-left (kept inside the grid's sides).

    Anything it now covers is pushed down.
    """
    current = _placed(layout, name)
    if size not in current.kind.sizes:
        raise LayoutError(f"{current.kind.label} can't be {size.label}.")
    if size.columns > layout.columns:
        raise LayoutError(f"A narrow window has no room for a {size.label.lower()} panel.")
    resized = _inside(current, current.column, current.row, layout.columns, size)
    if resized == current:
        return layout
    return _settle([resized], _in_order(p for p in layout if p.name != name), layout.columns)


def sizes_that_fit(layout: Layout, name: str) -> list[Size]:
    """Return the sizes the panel ``name`` could be changed to (pushing others down if need be)."""
    current = _placed(layout, name)
    fitting = []
    for size in current.kind.sizes:
        try:
            resize(layout, name, size)
        except LayoutError:
            continue
        fitting.append(size)
    return fitting


def nearest_size(kind: PanelKind, columns: int, rows: int, within: int = COLUMNS) -> Size:
    """Return the size ``kind`` may take that's closest to ``columns`` by ``rows`` cells.

    Used when a panel's corner is dragged: it snaps to a size no wider than ``within``
    columns (the grid's). Ties go to the smaller size.
    """
    return min(
        (size for size in kind.sizes if size.columns <= within),
        key=lambda size: (
            abs(size.columns - columns) + abs(size.rows - rows),
            size.columns * size.rows,
        ),
    )
