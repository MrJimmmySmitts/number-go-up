"""Changing the Town Square's layout: moving, resizing, adding and removing panels (no toolkit).

Moving a panel puts it where it's dropped, keeping its size. The panel it was
dropped on (if any) goes to where the moved one was, and anything still in the
way is pushed down until it fits. Resizing pushes things down the same way.
Once panels reach below the screen, rows left wholly empty are closed up, so
the square never scrolls past nothing.

A repeatable kind can be placed again (:func:`add`), in the first free space,
and a copy taken away (:func:`remove`), as long as one of its kind is left.

Every change returns a new :class:`~numbergoup.square.layout.Layout`, or raises
:class:`~numbergoup.square.layout.LayoutError` saying why it can't be done.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from numbergoup.square.layout import (
    COLUMNS,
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


def _free_spot(placements: list[Placement], kind: PanelKind, name: str) -> Placement | None:
    """Return the first free space a new :attr:`Size.WIDE` panel fits, if there's one."""
    spots = (
        Placement(kind, column, row, Size.WIDE, name)
        for row in range(MAX_ROWS)
        for column in range(COLUMNS - Size.WIDE.columns + 1)
    )
    return next(
        (
            spot
            for spot in spots
            if spot.fits_grid and not any(spot.overlaps(other) for other in placements)
        ),
        None,
    )


def new_name(layout: Layout, kind: PanelKind) -> str:
    """Return a name for another panel of ``kind``: its key, or its key and a number."""
    taken = {p.name for p in layout}
    if kind.key not in taken:
        return kind.key
    numbered = (f"{kind.key}-{n}" for n in range(2, len(taken) + 3))
    return next(name for name in numbered if name not in taken)  # one is free: more than taken


def with_every_panel(layout: Layout) -> Layout:
    """Return ``layout`` with any kind it lacks (one added since it was saved) put in.

    Each goes in the first free space it fits as :attr:`Size.WIDE`; one with no
    room is left out. Kinds in :data:`~numbergoup.square.layout.SET_ASIDE` are
    taken out instead, leaving their cells empty.
    """
    placements = [p for p in layout if p.kind not in SET_ASIDE]
    for kind in PanelKind:
        if kind in SET_ASIDE or layout.of_kind(kind):
            continue
        spot = _free_spot(placements, kind, new_name(make(placements), kind))
        if spot is not None:
            placements.append(spot)
    return make(placements)


def add(layout: Layout, kind: PanelKind) -> Layout:
    """Place another panel of ``kind`` in the first free space (:attr:`Size.WIDE`)."""
    if kind in SET_ASIDE:
        raise LayoutError(f"{kind.label} is set aside for now.")
    if layout.of_kind(kind) and not kind.repeatable:
        raise LayoutError(f"{kind.label} can only be shown once.")
    placements = list(layout)
    spot = _free_spot(placements, kind, new_name(layout, kind))
    if spot is None:
        raise LayoutError(f"There's no room left in the square for {kind.label}.")
    return make([*placements, spot])


def remove(layout: Layout, name: str) -> Layout:
    """Take away the panel placed as ``name``, as long as another of its kind is left."""
    gone = _placed(layout, name)
    if len(layout.of_kind(gone.kind)) < 2:
        raise LayoutError(f"The Town Square keeps at least one {gone.kind.label}.")
    return make(_close_gaps([p for p in layout if p.name != name]))


def move(layout: Layout, name: str, column: int, row: int) -> Layout:
    """Move the panel ``name`` so its top-left is at (``column``, ``row``), keeping its size.

    The panel covering that cell, if any, takes the moved one's old place
    (keeping its own size); anything else in the way is pushed down.
    """
    moving = _placed(layout, name)
    moved = _inside(moving, column, row)
    if moved == moving:
        return layout
    swapped = layout.at(moved.column, moved.row)
    first: list[Placement] = []
    if swapped is not None and swapped is not moving:
        first = [_inside(swapped, moving.column, moving.row)]
    rest = [p for p in layout if p.name != name and (not first or p is not swapped)]
    return _settle([moved], first + _in_order(rest))


def resize(layout: Layout, name: str, size: Size) -> Layout:
    """Give the panel ``name`` a new size from the same top-left (kept inside the grid's sides).

    Anything it now covers is pushed down.
    """
    current = _placed(layout, name)
    if size not in current.kind.sizes:
        raise LayoutError(f"{current.kind.label} can't be {size.label}.")
    resized = _inside(current, current.column, current.row, size)
    if resized == current:
        return layout
    return _settle([resized], _in_order(p for p in layout if p.name != name))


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
