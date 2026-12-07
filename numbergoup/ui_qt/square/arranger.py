"""Unlock Mode: turning drags and size picks into layout changes.

The :class:`Arranger` keeps the layout being edited. A drag or a size pick is
tried on the layout model (:mod:`numbergoup.square.arrange`), which pushes other
panels down to make room; one it can't make is refused with the reason. Dragging
a panel's corner snaps it to the nearest size
(:func:`~numbergoup.square.arrange.nearest_size`). A repeatable panel can be placed
again (:meth:`Arranger.add`), its slot made by the window, and a copy taken away.
Locking saves the layout.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QPoint

from numbergoup.square.arrange import add as add_panel
from numbergoup.square.arrange import move, nearest_size, resize, sizes_that_fit
from numbergoup.square.arrange import remove as remove_panel
from numbergoup.square.layout import (
    COLUMNS,
    DEFAULT,
    MAX_ROWS,
    Layout,
    LayoutError,
    PanelKind,
    Size,
)
from numbergoup.ui_qt.square.grid import SquareGrid
from numbergoup.ui_qt.square.slot import PanelSlot

MakeSlot = Callable[[PanelKind, str], PanelSlot]
"""Makes the slot (and panel) for a panel of a kind just placed under a name."""


class Arranger:
    """Moves and resizes the panels in a :class:`SquareGrid` while Unlock Mode is on."""

    def __init__(
        self,
        grid: SquareGrid,
        layout: Layout,
        *,
        save: Callable[[Layout], object],
        refuse: Callable[[str], object],
        make_slot: MakeSlot,
    ) -> None:
        """Show ``layout`` in ``grid``.

        ``save`` stores it on locking, ``refuse`` explains a no, and ``make_slot``
        makes the slot for a panel placed again.
        """
        self._grid = grid
        self._save = save
        self._refuse = refuse
        self._make_slot = make_slot
        self._dragging: str | None = None
        self._grab = (0, 0)  # the grabbed cell, relative to the panel's top-left
        self.layout = layout
        for placement in layout:
            if placement.name not in grid.slots:
                grid.add_slot(make_slot(placement.kind, placement.name))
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
        """Go back to the default layout (copies placed since are taken away)."""
        self._try(DEFAULT)

    def choose_size(self, name: str, size: Size) -> None:
        """Resize the panel ``name`` if there's room."""
        try:
            self._try(resize(self.layout, name, size))
        except LayoutError as error:
            self._refuse(str(error))

    def add(self, kind: PanelKind) -> None:
        """Place another panel of ``kind`` in the first free space, if there's room."""
        try:
            self._try(add_panel(self.layout, kind))
        except LayoutError as error:
            self._refuse(str(error))

    def remove(self, name: str) -> None:
        """Take the panel ``name`` away, if another of its kind is left."""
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
            column = min(max(column, 0), COLUMNS - current.size.columns)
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
        return nearest_size(placement.kind, column - placement.column + 1, row - placement.row + 1)

    def _resize_moved(self, name: str, point: QPoint) -> None:
        size = self.size_at(name, point)
        placement = self.layout.get(name)
        if size is None or placement is None:
            return
        try:
            resized = resize(self.layout, name, size).get(name)
        except LayoutError:
            column = min(placement.column, COLUMNS - size.columns)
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
        """Show ``layout``, making slots for panels it adds and dropping ones it takes away."""
        if layout == self.layout:
            return
        names = {placement.name for placement in layout}
        for placement in layout:
            if placement.name not in self._grid.slots:
                slot = self._make_slot(placement.kind, placement.name)
                self._grid.add_slot(slot)
                self._wire(slot)
        for name in [name for name in self._grid.slots if name not in names]:
            self._grid.remove_slot(name)
        self.layout = layout
        self._grid.apply(layout)
