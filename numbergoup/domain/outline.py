"""Bullets at levels, as notes and the journal keep them: the rules and how one is shown.

A bullet can sit under the one above it, up to :data:`MAX_BULLET_LEVEL` levels deep, and
no more than one level deeper than the bullet above it. The bullets under one, its
branch, go with it when it's moved or deleted.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from numbergoup.domain.constants import MAX_BULLET_LEVEL

BULLET_DOTS = ("•", "◦", "▪", "◦")
"""The dot shown before a bullet at each level, top first."""


def bullet_line(level: int, text: str, indent: str = "   ") -> str:
    """Return a bullet as one line of text: ``indent`` for each level, its dot, its text."""
    return f"{indent * level}{BULLET_DOTS[level % len(BULLET_DOTS)]}  {text}"


def tidy_levels(levels: Iterable[int]) -> tuple[int, ...]:
    """Keep levels possible: the first at 0, none past :data:`MAX_BULLET_LEVEL`.

    No bullet may be more than one level deeper than the bullet above it.
    """
    tidied: list[int] = []
    for level in levels:
        deepest = min(tidied[-1] + 1, MAX_BULLET_LEVEL) if tidied else 0
        tidied.append(max(0, min(level, deepest)))
    return tuple(tidied)


def branch_end(levels: Sequence[int], index: int) -> int:
    """Return the index just past the bullet at ``index`` and the bullets under it."""
    end = index + 1
    while end < len(levels) and levels[end] > levels[index]:
        end += 1
    return end
