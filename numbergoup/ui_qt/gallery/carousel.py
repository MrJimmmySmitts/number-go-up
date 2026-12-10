"""A row of cards shown a page at a time (Qt), like a carousel.

A stacking carousel puts its cards in columns as many cards tall as fit its
height (up to :data:`MAX_ROWS`), so a tall panel shows more cards a page instead
of stretching them.
The page in focus sits in the middle; faded glimpses of the pages either side
show at the edges, each with a slim full-height arrow bar. Dots underneath show which
page is in view. The arrows, the dots, the faded edges and the mouse wheel all
turn the page; the cards themselves are left alone for pressing and holding.
How the row splits into pages is worked out in :mod:`~numbergoup.ui_qt.gallery.paging`.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt
from PySide6.QtGui import QMouseEvent, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.ui_qt.gallery.dots import PageDots
from numbergoup.ui_qt.gallery.paging import Paging, page_of, page_offset, plan

CARD_WIDTH = 176
SPACING = 8
PEEK = 64  # the least of each neighbouring page that shows at the edges
BAR_WIDTH = 22  # the page-turning bars, as tall as the cards
GLIDE_MS = 260
WHEEL_NOTCH = 120
CARD_HEIGHT = 130  # the least a stacked card is given; spare height is shared out
MAX_ROWS = 4


class _Fade(QWidget):
    """A see-through veil over a neighbouring page's glimpse; clicking it turns to that page."""

    def __init__(self, carousel: Carousel, direction: int) -> None:
        super().__init__(carousel.rail)
        self._carousel = carousel
        self._direction = direction
        self.setObjectName("galleryFade")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Turn the page towards this side."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._carousel.step(self._direction)
        event.accept()


class _Rail(QScrollArea):
    """The scrolling row itself; the wheel turns pages instead of scrolling."""

    def __init__(self, carousel: Carousel) -> None:
        super().__init__(carousel)
        self._carousel = carousel
        self._wheel = 0
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Turn a page for each notch (a trackpad's small steps add up)."""
        delta = event.angleDelta()
        self._wheel += delta.y() or delta.x()
        while abs(self._wheel) >= WHEEL_NOTCH:
            step = -1 if self._wheel > 0 else 1
            self._wheel += step * WHEEL_NOTCH
            self._carousel.step(step)
        event.accept()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Re-stack for the new height and re-page for the new width."""
        super().resizeEvent(event)
        self._carousel.restack()
        self._carousel.relayout()


def rows_for(height: int) -> int:
    """Return how many rows of cards fit ``height`` pixels (at least one)."""
    return max(1, min(MAX_ROWS, (height + SPACING) // (CARD_HEIGHT + SPACING)))


class Carousel(QWidget):
    """A paged row. Add cards with :meth:`add`; they keep a fixed width."""

    def __init__(self, parent: QWidget | None = None, *, stack: bool = False) -> None:
        """Create an empty row; with ``stack``, cards stack in columns as tall as fit."""
        super().__init__(parent)
        self._stack = stack
        self.rows = 1
        self._items: list[tuple[QWidget, bool]] = []
        self.rail = _Rail(self)
        self.inner = QWidget()
        self.inner.setObjectName("galleryInner")
        self._row = QHBoxLayout(self.inner)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(SPACING)
        self._row.addStretch(1)
        self.rail.setWidget(self.inner)
        self.dots = PageDots()
        self.dots.chosen.connect(self.show_page)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        box.addWidget(self.rail, 1)
        box.addWidget(self.dots)
        self.fades = (_Fade(self, -1), _Fade(self, 1))
        self.arrows = (self._arrow("‹", -1), self._arrow("›", 1))
        self.paging = Paging(per_page=1, pages=1, margin=0, focus=0)
        self.current = 0
        bar = self.rail.horizontalScrollBar()
        self._glide = QPropertyAnimation(bar, b"value", self)
        self._glide.setDuration(GLIDE_MS)
        self._glide.setEasingCurve(QEasingCurve.Type.OutCubic)
        bar.rangeChanged.connect(lambda _low, _high: self._hold_place())
        self.relayout()

    def _arrow(self, text: str, direction: int) -> QPushButton:
        arrow = QPushButton(text, self.rail)
        arrow.setObjectName("carouselArrow")
        arrow.setFixedWidth(BAR_WIDTH)
        arrow.setCursor(Qt.CursorShape.PointingHandCursor)
        arrow.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        arrow.setToolTip("Previous page" if direction < 0 else "Next page")
        arrow.clicked.connect(lambda _checked=False: self.step(direction))
        return arrow

    # ----- contents -----

    def add(self, widget: QWidget, *, card: bool = True) -> None:
        """Add ``widget`` at the end of the row (cards get the standard width)."""
        if card:
            widget.setFixedWidth(CARD_WIDTH)
        self._items.append((widget, card))
        self._place(widget, card)
        # Never shorter than its cards: a panel too small to show them whole is refused.
        need = max(widget.minimumHeight(), widget.minimumSizeHint().height())
        self.rail.setMinimumHeight(max(self.rail.minimumHeight(), need))
        self.relayout()

    def _place(self, widget: QWidget, card: bool) -> None:
        """Put ``widget`` at the end: in the last column if it's a card with room there."""
        if not (card and self._stack):
            self._row.insertWidget(self._row.count() - 1, widget)  # before the trailing stretch
            return
        columns = self._columns()
        last = columns[-1] if columns else None
        if last is None or last.layout().count() >= self.rows:  # type: ignore[union-attr]
            last = QWidget()
            last.setObjectName("galleryColumn")
            last.setFixedWidth(CARD_WIDTH)
            column = QVBoxLayout(last)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(SPACING)
            self._row.insertWidget(self._row.count() - 1, last)
        last.layout().addWidget(widget)  # type: ignore[union-attr]

    def _columns(self) -> list[QWidget]:
        """Return the stacking columns, in order, while the last thing in the row is one."""
        found = self._in_row()
        return found if found and found[-1].objectName() == "galleryColumn" else []

    def _in_row(self) -> list[QWidget]:
        found = []
        for index in range(self._row.count()):
            item = self._row.itemAt(index)
            widget = item.widget() if item is not None else None
            if widget is not None:
                found.append(widget)
        return found

    def restack(self) -> None:
        """Stack the cards again if the height now fits a different number of rows."""
        if not self._stack:
            return
        rows = rows_for(self.rail.viewport().height())
        if rows == self.rows:
            return
        self.rows = rows
        for widget, _card in self._items:
            widget.setParent(None)  # type: ignore[call-overload]  # out of its old column
        for old in self._in_row():
            old.hide()
            old.deleteLater()
        while self._row.count() > 1:
            self._row.takeAt(0)
        for widget, card in self._items:
            self._place(widget, card)
            widget.show()

    def clear(self) -> None:
        """Remove everything from the row."""
        self._items = []
        while self._row.count() > 1:
            item = self._row.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.relayout()

    def widgets(self) -> list[QWidget]:
        """Return what's in the row, in order (each card, not the columns holding them)."""
        return [widget for widget, _card in self._items]

    def _widths(self) -> list[int]:
        return [
            w.maximumWidth() if w.minimumWidth() == w.maximumWidth() else w.sizeHint().width()
            for w in self._in_row()
        ]

    # ----- pages -----

    @property
    def pages(self) -> int:
        """Return how many pages there are."""
        return self.paging.pages

    def step(self, direction: int) -> None:
        """Turn to the next page (``1``) or the one before (``-1``)."""
        self.show_page(self.current + direction)

    def show_page(self, page: int, *, glide: bool = True) -> None:
        """Bring ``page`` (clamped) into focus, gliding there unless ``glide`` is false."""
        self.current = min(max(page, 0), self.pages - 1)
        target = page_offset(self.paging, self._widths(), SPACING, self.current)
        bar = self.rail.horizontalScrollBar()
        self._glide.stop()
        if glide and self.isVisible():
            self._glide.setStartValue(bar.value())
            self._glide.setEndValue(target)
            self._glide.start()
        else:
            bar.setValue(target)
        self._show_chrome()

    def relayout(self) -> None:
        """Work the pages out again (after a resize, or the cards changing)."""
        first = self.current * self.paging.per_page  # keep this column in view
        view = self.rail.viewport().width()
        self.paging = plan(view, self._widths(), SPACING, PEEK)
        margin = self.paging.margin
        # Room after the last card, so even a short last page can sit in focus.
        self._row.setContentsMargins(margin, 0, view if self.paging.paged else 0, 0)
        self.show_page(page_of(self.paging, first), glide=False)

    def _hold_place(self) -> None:
        """Stay on the current page when the row's size settles."""
        if self._glide.state() != QPropertyAnimation.State.Running:
            target = page_offset(self.paging, self._widths(), SPACING, self.current)
            self.rail.horizontalScrollBar().setValue(target)

    def _show_chrome(self) -> None:
        """Place the faded edges and arrows, and light the current dot."""
        paging = self.paging
        self.dots.show_pages(paging.pages, self.current)
        view = self.rail.viewport().geometry()
        edge = paging.margin - SPACING // 2
        sides = (
            (QRect(view.left(), view.top(), max(edge, 0), view.height()), self.current > 0),
            (
                QRect(
                    view.left() + paging.margin + paging.focus + SPACING // 2,
                    view.top(),
                    max(view.width() - paging.margin - paging.focus - SPACING // 2, 0),
                    view.height(),
                ),
                self.current < paging.pages - 1,
            ),
        )
        for (area, more), fade, arrow in zip(sides, self.fades, self.arrows, strict=True):
            shown = paging.paged and more
            fade.setGeometry(area)
            fade.setVisible(shown)
            arrow.setVisible(shown)
            if shown:
                fade.raise_()
                left = area.left() if arrow is self.arrows[0] else area.right() + 1 - BAR_WIDTH
                arrow.setGeometry(left, area.top(), BAR_WIDTH, area.height())
                arrow.raise_()
