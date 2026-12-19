"""Bullets as plain text, for copying out of a note or the journal and pasting in.

Copied bullets become a Markdown list, two spaces for each level (``- milk`` then
``  - oat``), which other apps read as a list and people read as one. Pasted text is
read back the same way, and so are the lists other apps make: tabs or any number of
spaces, and ``-``, ``*``, ``+``, ``•`` or numbered markers.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from numbergoup.domain.outline import tidy_levels

TAB_COLUMNS = 4
"""How many spaces a tab counts as when reading pasted indents."""

_MARKER = re.compile(r"(?:[-*+•◦▪‣]|\d{1,3}[.)])\s+")


def as_markdown(outline: Iterable[tuple[int, str]]) -> str:
    """Return bullets (level, text) as a Markdown list, one line each."""
    return "\n".join(f"{'  ' * level}- {text}" for level, text in outline)


def read_outline(text: str) -> list[tuple[int, str]]:
    """Return the bullets (level, text) in pasted text: one for each line with words.

    A line indented further than the one above sits under it; one indented as far as
    an earlier line is at that line's level. Levels are tidied
    (:func:`~numbergoup.domain.outline.tidy_levels`).
    """
    widths: list[int] = []  # the indent of each level open now
    found: list[tuple[int, str]] = []
    for line in text.splitlines():
        words = line.strip()
        if not words:
            continue
        indent = line[: len(line) - len(line.lstrip())]
        width = len(indent.expandtabs(TAB_COLUMNS))
        while widths and widths[-1] > width:
            widths.pop()
        if not widths or widths[-1] < width:
            widths.append(width)
        marker = _MARKER.match(words)
        found.append((len(widths) - 1, words[marker.end() :] if marker else words))
    levels = tidy_levels(level for level, _ in found)
    return [(level, words) for level, (_, words) in zip(levels, found, strict=True)]
