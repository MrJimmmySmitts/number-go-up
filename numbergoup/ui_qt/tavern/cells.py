"""Where the Tavern's grid lines are, worked out from where its panels really sit.

Qt's ``QGridLayout.cellRect`` isn't reliable once items span several cells, so
the grid measures its rows and columns from the geometry of what's in it: each
panel gives the start of its first row and column and the end of its last, and
each empty cell (a spacer) gives its own. Lines nothing gives are worked out
from their neighbours and the spacing, and a run of cells nothing separates is
shared out evenly (no one can see where those lines are anyway).

No toolkit here: positions are plain ``int`` pixels.
"""

from __future__ import annotations

from collections.abc import Sequence

Span = tuple[int, int]
"""A row's or column's first and last pixel."""


def spans(
    count: int,
    starts: Sequence[int | None],
    ends: Sequence[int | None],
    length: int,
    spacing: int,
) -> list[Span]:
    """Return the (first, last) pixel of each of ``count`` rows or columns.

    ``starts[i]`` and ``ends[i]`` are the known first and last pixels of row or
    column ``i`` (``None`` where unknown); ``length`` is the whole grid's size
    and ``spacing`` the gap between cells.
    """
    first: list[int | None] = list(starts)
    last: list[int | None] = list(ends)
    if first[0] is None:
        first[0] = 0
    if last[-1] is None:
        last[-1] = max(length - 1, 0)
    for index in range(count - 1):  # a known edge gives its neighbour's, across the gap
        end, start = last[index], first[index + 1]
        if end is not None and start is None:
            first[index + 1] = end + 1 + spacing
        elif start is not None and end is None:
            last[index] = start - 1 - spacing
    index = 0
    while index < count:
        start = first[index]
        assert start is not None  # the first is set, and each run ends where the next starts
        stop = index
        while last[stop] is None:
            stop += 1
        end = last[stop]
        assert end is not None
        cells = stop - index + 1
        size = (end - start + 1 - spacing * (cells - 1)) / cells
        for offset in range(cells):
            low = round(start + offset * (size + spacing))
            first[index + offset] = low
            last[index + offset] = round(start + offset * (size + spacing) + size) - 1
        last[stop] = end
        index = stop + 1
    return [(int(low), int(high)) for low, high in zip(first, last, strict=True)]  # type: ignore[arg-type]


def index_at(position: int, edges: Sequence[Span], spacing: int) -> int:
    """Return the row or column under ``position`` (a gap belongs to the cell before it)."""
    for index, (_low, high) in enumerate(edges):
        if position <= high + spacing:
            return index
    return len(edges) - 1
