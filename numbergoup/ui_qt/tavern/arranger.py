"""Unlock Mode: turning drags and size picks into layout changes.

The :class:`Arranger` keeps the layout being edited. A drag or a size pick is
tried on the layout model (:mod:`numbergoup.tavern`), which pushes other panels
down to make room; one it can't make is refused with the reason. Dragging a
panel's corner snaps it to the nearest size
(:func:`~numbergoup.tavern.nearest_size`). Locking saves the layout.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint

from numbergoup.tavern import (
    COLUMNS,
    DEFAULT,
    MAX_ROWS,
    Layout,
    LayoutError,
    PanelKind,
    Size,
    move,
    nearest_size,
    resize,
    sizes_that_fit,
)
from numbergoup.ui_qt.tavern.grid import TavernGrid


class Arranger:
    """Moves and resizes the panels in a :class:`TavernGrid` while Unlock Mode is on."""

    def __init__(
        self,
        grid: TavernGrid,
        layout: Layout,
        *,
        save: Callable[[Layout], object],
        refuse: Callable[[str], object],
    ) -> None:
        """Show ``layout`` in ``grid``; ``save`` stores it on locking, ``refuse`` explains a no."""
        self._grid = grid
        self._save = save
        self._refuse = refuse
        self._dragging: PanelKind | None = None
        self._grab = (0, 0)  # the grabbed cell, relative to the panel's top-left
        self.layout = layout
        grid.apply(layout)
        for kind, slot in grid.slots.items():
            cover = slot.cover
            cover.on_size = functools.partial(self.choose_size, kind)
            cover.drag_started.connect(lambda point, kind=kind: self._start(kind, point))
            cover.drag_moved.connect(self._moved)
            cover.drag_ended.connect(self._dropped)
            cover.grip.started.connect(self._resize_started)
            cover.grip.moved.connect(functools.partial(self._resize_moved, kind))
            cover.grip.ended.connect(functools.partial(self._resize_ended, kind))

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self._grid.unlocked

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on or off; turning it off saves the layout."""
        if on == self.unlocked:
            return
        self._grid.set_unlocked(on)
        if not on:
            self._dragging = None
            self._save(self.layout)

    def size_choices(self, kind: PanelKind) -> list[tuple[Size, bool]]:
        """Return the sizes ``kind`` may take, each with whether there's room for it now."""
        fitting = set(sizes_that_fit(self.layout, kind))
        return [(size, size in fitting) for size in kind.sizes]

    def reset(self) -> None:
        """Go back to the default layout."""
        self._try(DEFAULT)

    def choose_size(self, kind: PanelKind, size: Size) -> None:
        """Resize ``kind`` if there's room."""
        try:
            self._try(resize(self.layout, kind, size))
        except LayoutError as error:
            self._refuse(str(error))

    # ----- dragging -----

    def _start(self, kind: PanelKind, point: QPoint) -> None:
        placement = self.layout.get(kind)
        if placement is None:
            return
        column, row = self._grid.cell_at(point)
        self._dragging = kind
        self._grab = (column - placement.column, row - placement.row)
        self._grid.set_spare_row(True)

    def _destination(self, point: QPoint) -> tuple[int, int]:
        column, row = self._grid.cell_at(point)
        return column - self._grab[0], row - self._grab[1]

    def _moved(self, point: QPoint) -> None:
        if self._dragging is None:
            return
        try:
            moved = move(self.layout, self._dragging, *self._destination(point))
        except LayoutError:
            current = self.layout.get(self._dragging)
            assert current is not None
            column, row = self._destination(point)
            column = min(max(column, 0), COLUMNS - current.size.columns)
            row = min(max(row, 0), MAX_ROWS - current.size.rows)
            self._grid.show_target(replace(current, column=column, row=row), fits=False)
            return
        self._grid.show_target(moved.get(self._dragging))

    def _dropped(self, point: QPoint) -> None:
        kind, self._dragging = self._dragging, None
        self._grid.show_target(None)
        if kind is not None:
            try:
                self._try(move(self.layout, kind, *self._destination(point)))
            except LayoutError as error:
                self._refuse(str(error))
        self._grid.set_spare_row(False)

    # ----- dragging a corner -----

    def _resize_started(self) -> None:
        self._dragging = None  # a corner drag is never also a move
        self._grid.set_spare_row(True)

    def size_at(self, kind: PanelKind, point: QPoint) -> Size | None:
        """Return the size ``kind`` snaps to with its corner at the screen point ``point``."""
        placement = self.layout.get(kind)
        if placement is None:
            return None
        column, row = self._grid.cell_at(point)
        return nearest_size(kind, column - placement.column + 1, row - placement.row + 1)

    def _resize_moved(self, kind: PanelKind, point: QPoint) -> None:
        size = self.size_at(kind, point)
        placement = self.layout.get(kind)
        if size is None or placement is None:
            return
        try:
            resized = resize(self.layout, kind, size).get(kind)
        except LayoutError:
            column = min(placement.column, COLUMNS - size.columns)
            row = min(placement.row, MAX_ROWS - size.rows)
            self._grid.show_target(
                replace(placement, column=column, row=row, size=size), fits=False
            )
            return
        self._grid.show_target(resized)

    def _resize_ended(self, kind: PanelKind, point: QPoint) -> None:
        self._grid.show_target(None)
        size = self.size_at(kind, point)
        placement = self.layout.get(kind)
        if size is not None and placement is not None and size is not placement.size:
            self.choose_size(kind, size)
        self._grid.set_spare_row(False)

    # ----- applying -----

    def _try(self, layout: Layout) -> None:
        """Show ``layout``."""
        if layout != self.layout:
            self.layout = layout
            self._grid.apply(layout)
