"""The window's Tooltips level (Qt), and the fallback tooltip for anything without one.

:class:`~numbergoup.ui_qt.widgets.tip.ThemedTips` asks :func:`level` as each
tooltip is about to show: Off shows none, Useful only takes the flavour out of
item cards and gives nothing to an element without its own tooltip, and Full
gives such an element a card of its own with a line of flavour
(:func:`fallback`).
"""

from __future__ import annotations

import re

from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSlider,
    QAbstractSpinBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QTextEdit,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.service.book import Book
from numbergoup.wording.item_cards import ItemCard
from numbergoup.wording.tips import TIPS_SETTING, TipLevel, flavour, tip_level_named

_current = [TipLevel.FULL]  # the window's one level, read as each tooltip shows
_palette: list[Palette] = []  # the window's palette, for fallback cards

ELEMENTS = (
    QAbstractButton,
    QAbstractSlider,
    QAbstractSpinBox,
    QComboBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QTextEdit,
)
"""The kinds of widget that get a fallback tooltip: the ones a person looks at or uses."""
_FLAVOUR = re.compile(r"(?:<br>)?<span style=\"color: [^\"]*; font-style: italic;\">.*?</span>")


def level() -> TipLevel:
    """Return the Tooltips level in use."""
    return _current[0]


def set_level(chosen: TipLevel) -> None:
    """Show tooltips at ``chosen`` from now on."""
    _current[0] = chosen


def stored_level(book: Book) -> TipLevel:
    """Return the Tooltips level stored for this device (Full if none is)."""
    return tip_level_named(book.setting(TIPS_SETTING, ""))


def set_palette(palette: Palette) -> None:
    """Colour fallback tooltips in ``palette`` (the window's)."""
    _palette[:] = [palette]


def without_flavour(text: str) -> str:
    """Return a tooltip's text with an item card's line of flavour taken out."""
    return _FLAVOUR.sub("", text)


def _name(widget: QWidget) -> str:
    text = ""
    if isinstance(widget, (QAbstractButton, QLabel, QLineEdit)):
        text = widget.text()
    if not text and isinstance(widget, QLineEdit):
        text = widget.placeholderText()
    if not text and isinstance(widget, QComboBox):
        text = widget.currentText()
    if not text and isinstance(widget, QPlainTextEdit):
        text = widget.placeholderText()
    text = " ".join(re.sub(r"<[^>]+>", " ", text).split()).strip(" ▾▸›‹")
    return text[:60] or widget.accessibleName() or widget.objectName()


def palette() -> Palette | None:
    """Return the palette fallback tooltips are coloured in (``None`` before a window's)."""
    return _palette[0] if _palette else None


def fallback(widget: QWidget) -> ItemCard | None:
    """Return the card for ``widget`` when it has no tooltip: its name, with flavour.

    ``None`` when it isn't an element that gets one, or an element above it has a
    tooltip of its own (which Qt then shows instead).
    """
    if not isinstance(widget, ELEMENTS):
        return None
    above = widget.parentWidget()
    while above is not None:
        if above.toolTip():
            return None
        above = above.parentWidget()
    name = _name(widget)
    key = f"{type(widget).__name__}:{name}"
    return ItemCard(name or "Curio", None, "", (), (), "", flavour(key))
