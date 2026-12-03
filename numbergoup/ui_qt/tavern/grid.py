"""The Tavern's grid: panels placed by a :class:`~numbergoup.tavern.Layout`.

The grid has :data:`~numbergoup.tavern.COLUMNS` equal columns and
:data:`~numbergoup.tavern.ROWS` rows that share the height, except that a row
grows when a panel in it needs more room (so the stat bar's row can be as short
as a banner while a gallery's rows are tall enough for its cards). In Unlock
Mode it draws the cells, and where a dragged panel would land.
"""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QGridLayout, QSizePolicy, QSpacerItem, QWidget

from numbergoup.palette import Palette
from numbergoup.tavern import COLUMNS, ROWS, Layout, PanelKind, Placement
from numbergoup.ui_qt.tavern.slot import PanelSlot

SPACING = 14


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


class TavernGrid(QWidget):
    """Lays out :class:`PanelSlot` widgets; draws the cells in Unlock Mode."""

    def __init__(self, slots: Iterable[PanelSlot], palette: Palette) -> None:
        """Hold ``slots`` (one per panel kind); call :meth:`apply` to place them."""
        super().__init__()
        self.slots: dict[PanelKind, PanelSlot] = {slot.kind: slot for slot in slots}
        self._palette = palette
        self._layout: Layout | None = None
        self._unlocked = False
        self._mark = _DropMark(palette, self)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(SPACING)
        for row in range(ROWS):
            grid.setRowStretch(row, 1)
        for column in range(COLUMNS):
            grid.setColumnStretch(column, 1)
        self._grid = grid
        self._spacers: list[QSpacerItem] = []

    @property
    def layout_shown(self) -> Layout | None:
        """Return the layout being shown."""
        return self._layout

    def apply(self, layout: Layout) -> None:
        """Place the panels as ``layout`` says; the ones it leaves out are hidden."""
        for slot in self.slots.values():
            self._grid.removeWidget(slot)
        for spacer in self._spacers:
            self._grid.removeItem(spacer)
        # Empty cells keep their share of the space.
        expanding = QSizePolicy.Policy.Expanding
        self._spacers = [QSpacerItem(0, 0, expanding, expanding) for _ in self._empty(layout)]
        for spacer, (column, row) in zip(self._spacers, self._empty(layout), strict=True):
            self._grid.addItem(spacer, row, column)
        for kind, slot in self.slots.items():
            placement = layout.get(kind)
            if placement is None:
                slot.hide()
                continue
            self._grid.addWidget(
                slot, placement.row, placement.column, placement.size.rows, placement.size.columns
            )
            slot.set_unlocked(self._unlocked, placement.size)
            slot.show()
        self._layout = layout
        self._grid.activate()
        self.update()

    @staticmethod
    def _empty(layout: Layout) -> list[tuple[int, int]]:
        return [
            (column, row)
            for row in range(ROWS)
            for column in range(COLUMNS)
            if layout.at(column, row) is None
        ]

    def needs_height(self) -> int:
        """Return the least height the shown panels fit in."""
        self._grid.invalidate()
        return self._grid.minimumSize().height()

    # ----- Unlock Mode -----

    @property
    def unlocked(self) -> bool:
        """Return whether Unlock Mode is on."""
        return self._unlocked

    def set_unlocked(self, on: bool) -> None:
        """Cover the panels (and draw the cells) while Unlock Mode is on."""
        self._unlocked = on
        self._mark.hide()
        for kind, slot in self.slots.items():
            placement = self._layout.get(kind) if self._layout is not None else None
            slot.set_unlocked(on and placement is not None, placement.size if placement else None)
        self.update()

    def cell_at(self, point: QPoint) -> tuple[int, int]:
        """Return the (column, row) under the screen point ``point`` (clamped to the grid)."""
        local = self.mapFromGlobal(point)
        column = next(
            (c for c in range(COLUMNS) if local.x() < self._grid.cellRect(0, c).right() + SPACING),
            COLUMNS - 1,
        )
        row = next(
            (r for r in range(ROWS) if local.y() < self._grid.cellRect(r, 0).bottom() + SPACING),
            ROWS - 1,
        )
        return column, row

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

    def area(self, placement: Placement) -> QRect:
        """Return the rectangle ``placement``'s cells cover."""
        first = self._grid.cellRect(placement.row, placement.column)
        last = self._grid.cellRect(
            placement.row + placement.size.rows - 1,
            placement.column + placement.size.columns - 1,
        )
        return first.united(last)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        super().paintEvent(event)
        if not self._unlocked:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(self._palette.faint), 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        empty = self._empty(self._layout) if self._layout is not None else []
        for column, row in empty:
            painter.drawRoundedRect(self._grid.cellRect(row, column).adjusted(2, 2, -2, -2), 14, 14)
        painter.end()
