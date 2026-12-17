"""One panel in the Town Square's grid, with the cover Unlock Mode puts over it.

A panel folds to its title bar (:mod:`~numbergoup.ui_qt.square.fold_bar`): the slot
says so through :attr:`PanelSlot.on_fold`, and the grid decides what moves.

In Unlock Mode the cover hides the panel's own controls (so nothing is done by
accident) and offers a drag handle, a size picker, a grip in the bottom-right
corner to drag the panel bigger or smaller, and, on a panel there's another of,
a way to take it away. The slot only reports
what the user does; :class:`~numbergoup.ui_qt.square.arranger.Arranger`
decides what happens.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen, QPolygonF, QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.design import WindowSize, window_size
from numbergoup.square.layout import PanelKind, Size
from numbergoup.ui_qt.square.fold_bar import FoldBar, add_fold_button
from numbergoup.ui_qt.square.size_icon import size_icon
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card

DRAG_THRESHOLD = 6
GRIP_SIZE = 28

SizeChoices = Callable[[str], list[tuple[Size, bool]]]
"""The sizes the panel placed as a name may take now: each with whether there's room for it."""


def size_text(size: Size) -> str:
    """Return how a size is named to people: its name and columns by rows."""
    return f"{size.label} · {size.dimensions}"


def is_narrow(width: int) -> bool:
    """Return whether a panel ``width`` pixels wide shows its narrow form.

    By Material 3's window size classes (``design.window_size``): under 600 px a
    panel is compact, like a phone held upright. A one-column panel usually is; on
    a wide monitor it may have room for its full form.
    """
    return window_size(width) is WindowSize.COMPACT


def fit_panel(panel: QWidget, *, short: bool, narrow: bool) -> None:
    """Tell ``panel`` its shape, if it has a compact form (a ``fit_to(short, narrow)`` method)."""
    fit_to = getattr(panel, "fit_to", None)
    if callable(fit_to):
        fit_to(short=short, narrow=narrow)


class ResizeGrip(QLabel):
    """The corner a panel is dragged by to resize it; reports where the mouse is."""

    started = Signal()
    moved = Signal(QPoint)
    ended = Signal(QPoint)

    def __init__(self, parent: QWidget) -> None:
        """Make the grip; its parent places it in the corner."""
        super().__init__(parent)
        self.setObjectName("resizeGrip")  # its colour comes from the stylesheet
        self.setFixedSize(GRIP_SIZE, GRIP_SIZE)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self._held = False

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw a corner triangle with three grip lines across it."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colour = self.palette().color(self.foregroundRole())
        size = float(GRIP_SIZE)
        corner = QPolygonF([QPointF(size, 4), QPointF(size, size), QPointF(4, size)])
        fill = QColor(colour)
        fill.setAlpha(45)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawPolygon(corner)
        painter.setPen(QPen(colour, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for inset in (9.0, 15.0, 21.0):
            painter.drawLine(QPointF(size - 3, inset), QPointF(inset, size - 3))
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Start resizing."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._held = True
            self.started.emit()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Report where the grip has been dragged to."""
        if self._held:
            self.moved.emit(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Finish resizing."""
        if self._held:
            self._held = False
            self.ended.emit(event.globalPosition().toPoint())


class UnlockCover(QFrame):
    """The cover over a panel in Unlock Mode: drag it to move, pick a size from its button."""

    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_ended = Signal(QPoint)

    def __init__(
        self, kind: PanelKind, name: str, choices: SizeChoices, palette: Palette, parent: QWidget
    ) -> None:
        """Cover ``parent`` (the panel placed as ``name``); ``choices`` lists its sizes."""
        super().__init__(parent)
        self.kind = kind
        self.name = name
        self._palette = palette
        self._choices = choices
        self._pressed: QPoint | None = None
        self._dragging = False
        self._current: Size | None = None
        self.setObjectName("unlockOverlay")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        box = QHBoxLayout(self)  # in a row, so it fits a banner too
        box.setContentsMargins(12, 8, 12, 8)
        box.setSpacing(12)
        box.addStretch(1)
        for text, style in (("⠿", "unlockHandle"), (kind.label, "unlockName")):
            label = QLabel(text)
            label.setObjectName(style)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            box.addWidget(label)
        self.size_button = QPushButton("")
        self.size_button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(self.size_button, kind="picker")
        self.size_menu = QMenu(self.size_button)
        self.size_menu.aboutToShow.connect(self._fill_menu)
        self.size_button.setMenu(self.size_menu)
        box.addWidget(self.size_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.remove_button = QPushButton("✕ Remove")
        self.remove_button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(self.remove_button, kind="picker")
        self.remove_button.setToolTip("Take this panel away; Add panel puts it back")
        self.remove_button.clicked.connect(lambda _checked=False: self.on_remove())
        box.addWidget(self.remove_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        box.addStretch(1)
        self.grip = ResizeGrip(self)
        self.grip.setToolTip(card(palette, "Resize", hint="Drag the corner to resize the panel."))
        self.on_size: Callable[[Size], None] = lambda _size: None
        self.on_remove: Callable[[], None] = lambda: None
        self.hide()

    def show_size(self, size: Size) -> None:
        """Label the picker with the panel's current size."""
        self.size_button.setText(f"Size: {size_text(size)}")
        self.size_button.setIcon(size_icon(size, self._palette.primary, self._palette.border))
        self._current = size

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Keep the grip in the bottom right corner."""
        super().resizeEvent(event)
        self.grip.move(self.width() - GRIP_SIZE - 4, self.height() - GRIP_SIZE - 4)
        self.grip.raise_()

    def _fill_menu(self) -> None:
        self.size_menu.clear()
        for size, room in self._choices(self.name):
            icon = size_icon(size, self._palette.primary, self._palette.border)
            action = self.size_menu.addAction(icon, size_text(size))
            action.setCheckable(True)
            action.setChecked(size is self._current)
            action.setEnabled(room or size is self._current)
            action.triggered.connect(lambda _checked=False, chosen=size: self.on_size(chosen))

    # ----- dragging -----

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Note where a drag might start."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = event.globalPosition().toPoint()
            self._dragging = False
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Report where the mouse is once a drag is under way."""
        if self._pressed is None:
            return
        point = event.globalPosition().toPoint()
        if not self._dragging:
            if (point - self._pressed).manhattanLength() < DRAG_THRESHOLD:
                return
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(self._pressed)
        self.drag_moved.emit(point)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Finish the drag, if there was one."""
        dragging, self._dragging, self._pressed = self._dragging, False, None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        if dragging:
            self.drag_ended.emit(event.globalPosition().toPoint())


class PanelSlot(QWidget):
    """Holds one panel, with a notice line above it if needed; covered in Unlock Mode."""

    def __init__(
        self, kind: PanelKind, name: str, panel: QWidget, choices: SizeChoices, palette: Palette
    ) -> None:
        """Hold ``panel`` (a ``kind``, placed as ``name``)."""
        super().__init__()
        self.kind = kind
        self.name = name
        self.panel = panel
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.notice = QPushButton("")
        self.notice.setObjectName("slotNotice")
        self.notice.setCursor(Qt.CursorShape.PointingHandCursor)
        self.notice.clicked.connect(lambda _checked=False: self.on_notice())
        self.notice.hide()
        self.on_notice: Callable[[], None] = lambda: None
        box.addWidget(self.notice)
        self.fold_bar = FoldBar(kind.label, palette, self._ask_fold)
        self.fold_bar.hide()
        box.addWidget(self.fold_bar)
        box.addWidget(panel, 1)
        self.fold_button = add_fold_button(panel, palette, self._ask_fold)
        self.on_fold: Callable[[], None] = lambda: None
        """Asked to fold the panel, or open it: the grid decides."""
        self.folded = False
        self._palette = palette
        self.cover = UnlockCover(kind, name, choices, palette, self)
        self._short = False
        self._fitted: tuple[bool, bool] | None = None  # what the panel was last told

    def set_notice(self, text: str, tip: str = "") -> None:
        """Show ``text`` in a line above the panel (a click calls :attr:`on_notice`), or not."""
        self.notice.setText(text)
        self.notice.setToolTip(
            card(self._palette, "Full version", details=(tip,), hint="Click to unlock it.")
            if tip
            else ""
        )
        self.notice.setVisible(bool(text))

    def _ask_fold(self) -> None:
        self.on_fold()

    def set_folded(self, on: bool) -> None:
        """Show the panel folded to its bar, or open."""
        self.folded = on
        self.fold_bar.setVisible(on)
        self.panel.setVisible(not on)

    def folded_height(self) -> int:
        """Return how tall the slot is folded: its bar, and the notice line if it shows."""
        notice = self.notice.sizeHint().height() if not self.notice.isHidden() else 0
        return notice + self.fold_bar.sizeHint().height()

    def set_size(self, size: Size) -> None:
        """Let the panel switch to (or from) its compact form for ``size`` and its width."""
        self._short = size.short
        self._fit()

    def _fit(self) -> None:
        shape = (self._short, is_narrow(self.width()))
        if shape != self._fitted:
            self._fitted = shape
            fit_panel(self.panel, short=shape[0], narrow=shape[1])

    def set_unlocked(self, on: bool, size: Size | None = None) -> None:
        """Show or hide the cover (labelled with ``size``)."""
        if size is not None:
            self.cover.show_size(size)
        self.cover.setVisible(on)
        if on:
            self.cover.setGeometry(self.rect())
            self.cover.raise_()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Keep the cover over the whole slot, and the panel's form right for its width."""
        super().resizeEvent(event)
        self.cover.setGeometry(self.rect())
        self._fit()
