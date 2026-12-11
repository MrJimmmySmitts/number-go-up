"""Small pieces the mini window's pages share: names for the stylesheet, banners, notes."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

from PySide6.QtWidgets import QLabel, QWidget

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S, TITLE_SMALL, roles

if TYPE_CHECKING:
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
