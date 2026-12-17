"""The Town Square's grid: panels placed by a :class:`~numbergoup.square.layout.Layout`.

The grid has its layout's columns (four, or two in a narrow window), equal, and rows each a
quarter of the visible height (:data:`~numbergoup.square.layout.VISIBLE_ROWS` fill the
screen), never shorter than :data:`MIN_ROW_HEIGHT`. It places its panels itself,
so a cell's rectangle is plain arithmetic. When the panels reach below the
visible rows the grid grows taller and :class:`SquareView` scrolls it. In
Unlock Mode it outlines the empty cells; while a panel is dragged it adds one
spare row (to drop it into) and shows where it would land.

When the grid's shape calls for another number of columns
(:func:`~numbergoup.square.layout.columns_for`: snapped to half a screen, or back), it
says so through :attr:`SquareGrid.on_shape`, and is given the layout for that shape.

In a very narrow window (the grid under :data:`STACK_BELOW` wide, a phone's width) even
two columns would squeeze every panel, so the panels stack in one column instead, each
the full width and as tall as its rows, in reading order (by row, then column), and the
view scrolls. The saved layout is unchanged, and Unlock Mode shows the grid again (the
panels are covered then, so nothing is cut off) so they can still be moved.

A panel folds to its title bar (the accordion): the panels below it, in the columns it
covers, move up by what it gave back (:func:`~numbergoup.square.fold.fold_places`), and
stacked ones close up. The grid keeps which are folded and says so through
:attr:`SquareGrid.on_fold` to have it saved. Unlock Mode opens them all while the panels
are arranged, and folds them again after.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen, QResizeEvent
from PySide6.QtWidgets import QFrame, QScrollArea, QWidget
from sketchkit.palette import Palette

from numbergoup.square.fold import fold_places, toggled
from numbergoup.square.layout import (
    COLUMNS,
    MAX_ROWS,
    VISIBLE_ROWS,
    Layout,
    Placement,
    columns_for,
)
from numbergoup.ui_qt.square.slot import PanelSlot

SPACING = 14
MIN_ROW_HEIGHT = 190  # a one-row panel's compact form fits in this
STACK_BELOW = 600  # narrower than this (Material 3's Compact), the panels stack in one column


class _DropMark(QWidget):
    """Where a dragged panel would land, drawn over the panels."""

    def __init__(self, palette: Palette, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._palette = palette
        self.fits = True
        self.hide()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colour = QColor(self._palette.primary if self.fits else self._palette.red)
        painter.setPen(QPen(colour, 3))
        colour.setAlpha(60)
        painter.setBrush(colour)
        painter.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 18, 18)
        painter.end()


class SquareGrid(QWidget):
    """Places :class:`PanelSlot` widgets on the grid; draws the cells in Unlock Mode."""

    def __init__(self, slots: Iterable[PanelSlot], palette: Palette) -> None:
        """Hold ``slots`` (one per panel); call :meth:`apply` to place the ones a layout places."""
        super().__init__()
        self.slots: dict[str, PanelSlot] = {}
        for slot in slots:
            slot.setParent(self)
            slot.hide()
            slot.on_fold = functools.partial(self.fold, slot.name)
            self.slots[slot.name] = slot
        self._folded: frozenset[str] = frozenset()
        self._palette = palette
        self._layout: Layout | None = None
        self._unlocked = False
        self._spare_row = False
        self._visible_height = MIN_ROW_HEIGHT * VISIBLE_ROWS
        self._mark = _DropMark(palette, self)
        self.on_shape: Callable[[int], object] | None = None
        """Told the columns the grid's shape calls for, when its layout has others."""
        self.on_fold: Callable[[frozenset[str]], object] | None = None
        """Told the folded panels when one is folded or opened, to keep them."""

    @property
    def folded(self) -> frozenset[str]:
        """Return the names of the folded panels."""
        return self._folded

    def set_folded(self, names: frozenset[str]) -> None:
        """Fold the panels ``names`` names and open the rest."""
        self._folded = names
        self._show_folds()
        self._place()

    def fold(self, name: str) -> None:
        """Fold the panel placed as ``name``, or open it if it's folded; say so to be kept."""
        self.set_folded(toggled(self._folded, name))
        if self.on_fold is not None:
            self.on_fold(self._folded)

    def _show_folds(self) -> None:
        """Show each panel folded or open (all open in Unlock Mode)."""
        for name, slot in self.slots.items():
            slot.set_folded(name in self._folded and not self._unlocked)

    @property
    def layout_shown(self) -> Layout | None:
        """Return the layout being shown."""
        return self._layout

    def apply(self, layout: Layout) -> None:
        """Place the panels as ``layout`` says; the ones it leaves out are hidden."""
        self._layout = layout
        for name, slot in self.slots.items():
            placement = layout.get(name)
            if placement is None:
                slot.hide()
                continue
            slot.set_size(placement.size)
            slot.set_unlocked(self._unlocked, placement.size)
            slot.show()
        self._place()

    # ----- geometry -----

    @property
    def rows(self) -> int:
        """Return how many rows the grid has now (one spare while a panel is dragged)."""
        rows = self._layout.rows if self._layout is not None else VISIBLE_ROWS
        return min(rows + (1 if self._spare_row else 0), MAX_ROWS)

    @property
    def row_height(self) -> int:
        """Return one row's height: a quarter of what's visible, at least the minimum."""
        free = self._visible_height - SPACING * (VISIBLE_ROWS - 1)
        return max(MIN_ROW_HEIGHT, free // VISIBLE_ROWS)

    @property
    def columns(self) -> int:
        """Return how many columns the grid has: its layout's."""
        return self._layout.columns if self._layout is not None else COLUMNS

    @property
    def column_width(self) -> float:
        """Return one column's width."""
        columns = self.columns
        return max(self.width() - SPACING * (columns - 1), columns) / columns

    def _check_shape(self) -> None:
        """Ask for the layout with the columns this shape calls for, if it's not showing."""
        wanted = columns_for(self.width(), self._visible_height)
        if self._layout is not None and self.on_shape is not None and wanted != self.columns:
            self.on_shape(wanted)

    def set_visible_height(self, height: int) -> None:
        """Size the rows so :data:`VISIBLE_ROWS` of them fill ``height``."""
        if height != self._visible_height:
            self._visible_height = height
            self._place()
            self._check_shape()

    @property
    def stacked(self) -> bool:
        """Return whether the panels are stacked in one column (a narrow window)."""
        return self._layout is not None and not self._unlocked and self.width() < STACK_BELOW

    def _place(self) -> None:
        if self.stacked:
            self._stack()
            return
        rows = self.rows
        height = rows * self.row_height + (rows - 1) * SPACING
        if self._layout is not None:
            places = fold_places(
                self._layout,
                set() if self._unlocked else self._folded,
                row_height=self.row_height,
                spacing=SPACING,
                folded_height=self._folded_height,
            )
            for placement in self._layout:
                slot = self.slots.get(placement.name)
                if slot is not None:
                    area, place = self.area(placement), places[placement.name]
                    slot.setGeometry(area.x(), place.top, area.width(), place.height)
            if self._folded and not self._unlocked:  # (folds may leave less to scroll)
                height = max([0, *(place.bottom for place in places.values())])
        self.setFixedHeight(height)
        self.update()

    def _folded_height(self, name: str) -> int:
        slot = self.slots.get(name)
        return slot.folded_height() if slot is not None else self.row_height

    def _stack(self) -> None:
        """Place the panels one under another, each the full width and its rows tall."""
        assert self._layout is not None
        top = 0
        for placement in sorted(self._layout, key=lambda p: (p.row, p.column)):
            slot = self.slots.get(placement.name)
            if slot is None:
                continue
            rows = placement.size.rows
            height = rows * self.row_height + (rows - 1) * SPACING
            if placement.name in self._folded:
                height = min(slot.folded_height(), height)
            slot.setGeometry(0, top, self.width(), height)
            top += height + SPACING
        self.setFixedHeight(max(top - SPACING, 0))
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Place the slots again for the new size (in the layout for its shape)."""
        super().resizeEvent(event)
        self._place()
        self._check_shape()

    def cell_rect(self, column: int, row: int, columns: int = 1, rows: int = 1) -> QRect:
        """Return the rectangle of a block of cells."""
        step_x = self.column_width + SPACING
        step_y = self.row_height + SPACING
        left = round(column * step_x)
        right = round((column + columns) * step_x - SPACING)
        top = row * step_y
        bottom = (row + rows) * step_y - SPACING
        return QRect(left, top, right - left, bottom - top)

    def area(self, placement: Placement) -> QRect:
        """Return the rectangle ``placement``'s cells cover."""
        size = placement.size
        return self.cell_rect(placement.column, placement.row, size.columns, size.rows)

    def cell_at(self, point: QPoint) -> tuple[int, int]:
        """Return the (column, row) under the screen point ``point`` (clamped to the grid)."""
        local = self.mapFromGlobal(point)
        column = int(local.x() // (self.column_width + SPACING))
        row = int(local.y() // (self.row_height + SPACING))
        return min(max(column, 0), self.columns - 1), min(max(row, 0), self.rows - 1)

    # ----- Unlock Mode -----

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self._unlocked

    def set_unlocked(self, on: bool) -> None:
        """Cover the panels (and draw the cells) while Unlock Mode is on."""
        self._unlocked = on
        self._spare_row = False
        self._mark.hide()
        for name, slot in self.slots.items():
            layout = self._layout
            placement = layout.get(name) if layout is not None else None
            slot.set_unlocked(on and placement is not None, placement.size if placement else None)
        self._show_folds()
        self._place()

    def set_spare_row(self, on: bool) -> None:
        """Add a spare row below the panels (while one is dragged), or take it away."""
        if on != self._spare_row:
            self._spare_row = on
            self._place()

    def show_target(self, placement: Placement | None, *, fits: bool = True) -> None:
        """Outline where a dragged panel would land (red if it can't), or nothing."""
        if placement is None:
            self._mark.hide()
            return
        self._mark.fits = fits
        self._mark.setGeometry(self.area(placement))
        self._mark.show()
        self._mark.raise_()
        self._mark.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Outline the empty cells while the layout is unlocked."""
        super().paintEvent(event)
        if not self._unlocked or self._layout is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(self._palette.faint), 1.5, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for row in range(self.rows):
            for column in range(self.columns):
                if self._layout.at(column, row) is None:
                    box = self.cell_rect(column, row).adjusted(2, 2, -2, -2)
                    painter.drawRoundedRect(box, 14, 14)
        painter.end()


class SquareView(QScrollArea):
    """Scrolls the grid up and down when its panels reach below the screen."""

    def __init__(self, grid: SquareGrid) -> None:
        """Show ``grid``, its rows sized to this view's height."""
        super().__init__()
        self.grid = grid
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.setWidget(grid)
        grid.setAutoFillBackground(False)  # setWidget turns it on; the page shows through

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Tell the grid how much of it the viewport shows."""
        super().resizeEvent(event)
        self.grid.set_visible_height(self.viewport().height())
