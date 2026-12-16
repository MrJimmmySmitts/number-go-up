"""Unlock Mode: turning drags and size picks into layout changes.

The :class:`Arranger` keeps the layout being edited. A drag or a size pick is
tried on the layout model (:mod:`numbergoup.square.arrange`), which pushes other
panels down to make room; one it can't make is refused with the reason. Dragging
a panel's corner snaps it to the nearest size
(:func:`~numbergoup.square.arrange.nearest_size`). Any panel can be taken away
(:meth:`Arranger.remove`), which hides it, and put back (:meth:`Arranger.add`).
Locking saves the layout. A narrow window has a layout of its own (two columns):
:meth:`Arranger.switch` shows it in place of the wide one, or back.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint

from numbergoup.square.arrange import add as add_panel
from numbergoup.square.arrange import default_for, move, nearest_size, resize, sizes_that_fit
from numbergoup.square.arrange import remove as remove_panel
from numbergoup.square.layout import MAX_ROWS, Layout, LayoutError, PanelKind, Size
from numbergoup.ui_qt.square.grid import SquareGrid
from numbergoup.ui_qt.square.slot import PanelSlot


class Arranger:
    """Moves and resizes the panels in a :class:`SquareGrid` while Unlock Mode is on."""

    def __init__(
        self,
        grid: SquareGrid,
        layout: Layout,
        *,
        save: Callable[[Layout], object],
        refuse: Callable[[str], object],
    ) -> None:
        """Show ``layout`` in ``grid`` (which holds every panel, placed or not).

        ``save`` stores it on locking, and ``refuse`` explains a no.
        """
        self._grid = grid
        self._save = save
        self._refuse = refuse
        self._dragging: str | None = None
        self._grab = (0, 0)  # the grabbed cell, relative to the panel's top-left
        self.layout = layout
        for slot in grid.slots.values():
            self._wire(slot)
        grid.apply(layout)

    def _wire(self, slot: PanelSlot) -> None:
        """Connect ``slot``'s cover to the layout changes it asks for."""
        name, cover = slot.name, slot.cover
        cover.on_size = functools.partial(self.choose_size, name)
        cover.on_remove = functools.partial(self.remove, name)
        cover.drag_started.connect(lambda point, name=name: self._start(name, point))
        cover.drag_moved.connect(self._moved)
        cover.drag_ended.connect(self._dropped)
        cover.grip.started.connect(self._resize_started)
        cover.grip.moved.connect(functools.partial(self._resize_moved, name))
        cover.grip.ended.connect(functools.partial(self._resize_ended, name))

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

    def size_choices(self, name: str) -> list[tuple[Size, bool]]:
        """Return the sizes the panel ``name`` may take, each with whether there's room now."""
        placement = self.layout.get(name)
        if placement is None:
            return []
        fitting = set(sizes_that_fit(self.layout, name))
        return [(size, size in fitting) for size in placement.kind.sizes]

    def reset(self) -> None:
        """Go back to the default layout (for the grid's columns)."""
        self._try(default_for(self.layout.columns))

    def switch(self, layout: Layout) -> None:
        """Show ``layout`` (the other shape's) in place of this one, locking this one first."""
        self.set_unlocked(False)
        self._try(layout)

    def choose_size(self, name: str, size: Size) -> None:
        """Resize the panel ``name`` if there's room."""
        try:
            self._try(resize(self.layout, name, size))
        except LayoutError as error:
            self._refuse(str(error))

    def add(self, kind: PanelKind) -> None:
        """Put the panel ``kind`` back in the first free space, if there's room."""
        try:
            self._try(add_panel(self.layout, kind))
        except LayoutError as error:
            self._refuse(str(error))

    def remove(self, name: str) -> None:
        """Take the panel ``name`` away (Add panel puts it back)."""
        try:
            self._try(remove_panel(self.layout, name))
        except LayoutError as error:
            self._refuse(str(error))

    # ----- dragging -----

    def _start(self, name: str, point: QPoint) -> None:
        placement = self.layout.get(name)
        if placement is None:
            return
        column, row = self._grid.cell_at(point)
        self._dragging = name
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
            column = min(max(column, 0), self.layout.columns - current.size.columns)
            row = min(max(row, 0), MAX_ROWS - current.size.rows)
            self._grid.show_target(replace(current, column=column, row=row), fits=False)
            return
        self._grid.show_target(moved.get(self._dragging))

    def _dropped(self, point: QPoint) -> None:
        name, self._dragging = self._dragging, None
        self._grid.show_target(None)
        if name is not None:
            try:
                self._try(move(self.layout, name, *self._destination(point)))
            except LayoutError as error:
                self._refuse(str(error))
        self._grid.set_spare_row(False)

    # ----- dragging a corner -----

    def _resize_started(self) -> None:
        self._dragging = None  # a corner drag is never also a move
        self._grid.set_spare_row(True)

    def size_at(self, name: str, point: QPoint) -> Size | None:
        """Return the size the panel ``name`` snaps to with its corner at the screen ``point``."""
        placement = self.layout.get(name)
        if placement is None:
            return None
        column, row = self._grid.cell_at(point)
        columns, rows = column - placement.column + 1, row - placement.row + 1
        return nearest_size(placement.kind, columns, rows, self.layout.columns)

    def _resize_moved(self, name: str, point: QPoint) -> None:
        size = self.size_at(name, point)
        placement = self.layout.get(name)
        if size is None or placement is None:
            return
        try:
            resized = resize(self.layout, name, size).get(name)
        except LayoutError:
            column = min(placement.column, self.layout.columns - size.columns)
            row = min(placement.row, MAX_ROWS - size.rows)
            self._grid.show_target(
                replace(placement, column=column, row=row, size=size), fits=False
            )
            return
        self._grid.show_target(resized)

    def _resize_ended(self, name: str, point: QPoint) -> None:
        self._grid.show_target(None)
        size = self.size_at(name, point)
        placement = self.layout.get(name)
        if size is not None and placement is not None and size is not placement.size:
            self.choose_size(name, size)
        self._grid.set_spare_row(False)

    # ----- applying -----

    def _try(self, layout: Layout) -> None:
        """Show ``layout``: the panels it leaves out are hidden."""
        if layout == self.layout:
            return
        self.layout = layout
        self._grid.apply(layout)
