"""Folding a Town Square panel on the desktop (the accordion): its arrow, and its folded bar.

An open panel gets an arrow at the start of its banner (:func:`add_fold_button`); a
click folds it. Folded, the panel is hidden and a :class:`FoldBar` takes its place: a
banner with the panel's name, rounded all round, which a click anywhere on opens again.
The grid moves the panels below a folded one up (:mod:`numbergoup.square.fold`).
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card

OPEN_ARROW = "▾"
FOLDED_ARROW = "▸"


def fold_arrow(folded: bool, palette: Palette, on_click: Callable[[], None]) -> QPushButton:
    """Return the arrow that folds a panel (``▾``), or opens a ``folded`` one (``▸``)."""
    text, tip = (FOLDED_ARROW, "Unfold") if folded else (OPEN_ARROW, "Fold")
    button = QPushButton(text)
    button.setObjectName("foldArrow")
    # Only as wide as the arrow: a banner with no stretch (the Character's) would widen it.
    button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    set_kind(button, kind="ghost")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setToolTip(card(palette, tip, hint="What's folded stays folded on this computer."))
    button.clicked.connect(lambda _checked=False: on_click())
    return button


def add_fold_button(
    panel: QWidget, palette: Palette, on_click: Callable[[], None]
) -> QPushButton | None:
    """Put a fold arrow at the start of ``panel``'s banner; ``None`` if it has no banner."""
    banner = panel.findChild(QFrame, "banner")
    row = banner.layout() if banner is not None else None
    if not isinstance(row, QHBoxLayout):
        return None
    button = fold_arrow(False, palette, on_click)
    row.insertWidget(0, button, 0, Qt.AlignmentFlag.AlignVCenter)
    return button


class FoldBar(QFrame):
    """A folded panel: a banner with its name; a click on it opens the panel again."""

    def __init__(self, name: str, palette: Palette, on_open: Callable[[], None]) -> None:
        """Make the bar for the panel called ``name``; ``on_open`` unfolds it."""
        super().__init__()
        self.setObjectName("banner")
        set_kind(self, folded=True)  # (rounded all round: it's all there is of the panel)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._on_open = on_open
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_XL, SPACE_XS, SPACE_XL, SPACE_XS)
        row.setSpacing(SPACE_S)
        self.arrow = fold_arrow(True, palette, on_open)
        row.addWidget(self.arrow, 0, Qt.AlignmentFlag.AlignVCenter)
        title = QLabel(name)
        title.setObjectName("heading")
        row.addWidget(title, 1)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Open the panel on a click anywhere on the bar."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_open()
        event.accept()
