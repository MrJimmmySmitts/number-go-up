"""Small pieces the mini window's pages share: names for the stylesheet, banners, notes.

A section's banner can fold it (:class:`FoldHeading`): a click anywhere on it, or on its
arrow, asks to fold the section, or to open it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, SPACE_XS, TITLE_SMALL, roles
from numbergoup.ui_qt.square.fold_bar import fold_arrow

if TYPE_CHECKING:
    from collections.abc import Callable

    from PySide6.QtGui import QMouseEvent
    from sketchkit.palette import Palette

W = TypeVar("W", bound=QWidget)


def named(widget: W, name: str) -> W:
    """Give ``widget`` an object name for the stylesheet."""
    widget.setObjectName(name)
    return widget


def heading(text: str, palette: Palette) -> QLabel:
    """A section's banner, as the phone's: the name in the highlight over a line of it."""
    label = QLabel(text)
    label.setStyleSheet(
        f"color: {palette.primary}; background: {roles(palette).banner};"
        f" border-bottom: 1px solid {palette.primary}; font-size: {TITLE_SMALL.size}px;"
        f" font-weight: 600; padding: {SPACE_S}px {SPACE_M}px;"
        f" border-top-left-radius: {CORNER_M}px; border-top-right-radius: {CORNER_M}px;"
    )
    return label


def note(text: str) -> QLabel:
    """A line of small, wrapped words."""
    label = named(QLabel(text), "small")
    label.setWordWrap(True)
    return label


class FoldHeading(QFrame):
    """A section's banner, as :func:`heading`'s, with an arrow; a click folds or opens it."""

    def __init__(
        self, text: str, palette: Palette, *, folded: bool, on_click: Callable[[], None]
    ) -> None:
        """Make the banner called ``text`` for a section ``folded`` or not."""
        super().__init__()
        self.setObjectName("miniFold")
        corners = (
            f"border-radius: {CORNER_M}px;"
            if folded
            else f"border-top-left-radius: {CORNER_M}px; border-top-right-radius: {CORNER_M}px;"
        )
        self.setStyleSheet(
            f"QFrame#miniFold {{ background: {roles(palette).banner};"
            f" border-bottom: 1px solid {palette.primary}; {corners} }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.folded = folded
        self._on_click = on_click
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_M, SPACE_XS, SPACE_S, SPACE_XS)
        row.setSpacing(SPACE_S)
        title = QLabel(text)
        title.setStyleSheet(
            f"color: {palette.primary}; background: transparent;"
            f" font-size: {TITLE_SMALL.size}px; font-weight: 600;"
        )
        row.addWidget(title, 1)
        self.arrow = fold_arrow(folded, palette, on_click)
        row.addWidget(self.arrow, 0, Qt.AlignmentFlag.AlignVCenter)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Fold or open the section on a click anywhere on the banner."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click()
        event.accept()
