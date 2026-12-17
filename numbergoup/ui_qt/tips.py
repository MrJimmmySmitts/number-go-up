"""The window's Tooltips level (Qt).

:class:`~numbergoup.ui_qt.widgets.tip.ThemedTips` asks :func:`level` as each
tooltip is about to show: Off shows none, Useful only takes the flavour out of
item cards, and Full shows them whole. An element with nothing useful to say has
no tooltip at all.
"""

from __future__ import annotations

import re

from numbergoup.service.book import Book
from numbergoup.wording.tips import TIPS_SETTING, TipLevel, tip_level_named

_current = [TipLevel.FULL]  # the window's one level, read as each tooltip shows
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


def without_flavour(text: str) -> str:
    """Return a tooltip's text with an item card's line of flavour taken out."""
    return _FLAVOUR.sub("", text)
