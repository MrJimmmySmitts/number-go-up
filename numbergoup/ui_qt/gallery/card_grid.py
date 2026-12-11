"""Cards in an even grid that fills its width, a page at a time when they overflow (Qt).

The design rules (``docs/design.md``) for a grid of cards: rows fill from the left
and the cards widen to share the row evenly, between a smallest and a largest width,
so there is no column of cards on one side and empty space on the other. The cards
keep one height. As many rows show as fit; when the cards overflow, they page, with
arrows and dots underneath (and the mouse wheel). Anything that isn't a card (a
message such as "nothing here") takes a row of its own, after the cards.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent, QWheelEvent
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import SPACE_M, SPACE_S
from numbergoup.ui_qt.gallery.dots import PageDots
from numbergoup.ui_qt.transitions import changing

GAP = SPACE_M
LEAST_HEIGHT = 72
"""The shortest a card is squeezed to when its panel is shorter than a card."""
GIVE = SPACE_S
"""How much shorter than its height a card may be made, so one more row fits."""
WHEEL_NOTCH = 120


class _Area(QWidget):
    """Where the cards sit; it places them itself, by hand, when its size changes."""

    def __init__(self, grid: CardGrid) -> None:
        super().__init__(grid)
        self._grid = grid
        self._wheel = 0

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Lay the cards out for the new size."""
        super().resizeEvent(event)
        self._grid.relayout()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Turn a page for each notch (a trackpad's small steps add up)."""
        delta = event.angleDelta()
        self._wheel += delta.y() or delta.x()
        while abs(self._wheel) >= WHEEL_NOTCH:
            step = -1 if self._wheel > 0 else 1
            self._wheel += step * WHEEL_NOTCH
            self._grid.step(step)
        event.accept()


class CardGrid(QWidget):
    """An even grid of cards, as many columns as fit and as many rows, paged."""

    def __init__(
        self,
        *,
        least_width: int,
        most_width: int,
        card_height: int,
        parent: QWidget | None = None,
    ) -> None:
        """Make an empty grid of cards ``least_width`` to ``most_width`` wide."""
        super().__init__(parent)
        self.least_width = least_width
        self.most_width = most_width
        self.card_height = card_height
        self.columns = 1
        self.rows = 1
        self.current = 0
        self._pages: list[list[tuple[QWidget, bool]]] = [[]]
        self._items: list[tuple[QWidget, bool]] = []
        self._lines: list[list[tuple[QWidget, bool]]] = []
        self.area = _Area(self)
        self.area.setMinimumHeight(min(card_height, LEAST_HEIGHT))
        self.dots = PageDots()
        self.dots.chosen.connect(self.show_page)
        self.back = self._arrow("‹", -1)
        self.ahead = self._arrow("›", 1)
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(SPACE_S)
        footer.addWidget(self.back)
        footer.addWidget(self.dots, 1)
        footer.addWidget(self.ahead)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_S)
        box.addWidget(self.area, 1)
        box.addLayout(footer)
        self.relayout()

    def _arrow(self, text: str, direction: int) -> QPushButton:
        arrow = QPushButton(text)
        arrow.setToolTip("The page before" if direction < 0 else "The page after")
        arrow.setObjectName("gridArrow")
        arrow.setCursor(Qt.CursorShape.PointingHandCursor)
        arrow.clicked.connect(lambda _checked=False: self.step(direction))
        return arrow

    # ----- contents -----

    def add(self, widget: QWidget, *, card: bool = True) -> None:
        """Add ``widget`` at the end: a card in the grid, or anything else on a row of its own."""
        widget.setParent(self.area)
        self._items.append((widget, card))
        self.relayout()

    def clear(self) -> None:
        """Remove everything."""
        for widget, _card in self._items:
            widget.hide()
            widget.deleteLater()
        self._items = []
        self.relayout()

    def widgets(self) -> list[QWidget]:
        """Return what's in the grid, in order."""
        return [widget for widget, _card in self._items]

    # ----- pages -----

    @property
    def pages(self) -> int:
        """Return how many pages there are."""
        return len(self._pages)

    def step(self, direction: int) -> None:
        """Turn to the next page (``1``) or the one before (``-1``)."""
        self.show_page(self.current + direction)

    def show_page(self, page: int) -> None:
        """Show ``page`` (kept within the pages there are), sliding from the one before."""
        page = min(max(page, 0), self.pages - 1)
        direction = (page > self.current) - (page < self.current)
        self.current = page
        if not direction:
            self._place()
            return
        with changing(self.area, direction):
            self._place()

    def row_height(self) -> int:
        """Return how tall each card is now: its own height, or its share of what there is."""
        share = (self.area.height() - GAP * (self.rows - 1)) // self.rows
        return max(1, min(self.card_height, share))

    def card_width(self) -> int:
        """Return how wide each card is now."""
        width = self.area.width()
        spare = width - GAP * (self.columns - 1)
        return max(1, min(self.most_width, spare // self.columns))

    def relayout(self) -> None:
        """Work the columns, rows and pages out again, for the size and the cards there are."""
        width, height = self.area.width(), self.area.height()
        self.columns = max(1, (width + GAP) // (self.least_width + GAP))
        self.rows = max(1, (height + GAP) // (self.card_height - GIVE + GAP))
        lines: list[list[tuple[QWidget, bool]]] = []
        for item in self._items:
            fits = lines and lines[-1][-1][1] and item[1] and len(lines[-1]) < self.columns
            if fits:
                lines[-1].append(item)
            else:
                lines.append([item])
        self._pages = [
            [item for line in lines[start : start + self.rows] for item in line]
            for start in range(0, len(lines), self.rows)
        ] or [[]]
        self._lines = lines
        self.current = min(self.current, self.pages - 1)
        self._place()

    def _place(self) -> None:
        """Show the current page's cards in their places, and hide the rest."""
        showing = {id(widget) for widget, _card in self._pages[self.current]}
        first_line = self.current * self.rows
        card_width = self.card_width()
        card_height = self.row_height()
        for index, line in enumerate(self._lines):
            top = (index - first_line) * (card_height + GAP)
            for column, (widget, card) in enumerate(line):
                if id(widget) not in showing:
                    widget.hide()
                    continue
                if card:
                    left = column * (card_width + GAP)
                    widget.setGeometry(left, top, card_width, card_height)
                else:
                    height = max(card_height, widget.sizeHint().height())
                    widget.setGeometry(0, top, self.area.width(), height)
                widget.show()
        paged = self.pages > 1
        self.dots.show_pages(self.pages, self.current)
        self.dots.setVisible(paged)
        for arrow, more in (
            (self.back, self.current > 0),
            (self.ahead, self.current < self.pages - 1),
        ):
            arrow.setVisible(paged)
            arrow.setEnabled(more)
