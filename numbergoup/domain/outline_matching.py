"""Which saved bullets an edited outline's lines are, so saving changes only what changed.

The journal keeps each bullet as its own row, but its editor is one text, where
typing, pasting, joining and undoing all move lines about. Rather than tracking rows
through each edit, saving matches the lines as they are now against the bullets as
they were saved (as a diff does): a line kept or changed in place keeps its bullet,
and the rest are new bullets or gone ones.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher


@dataclass(frozen=True)
class Matching:
    """How lines as typed line up with the bullets as saved.

    ``kept[i]`` is the index of the saved bullet line ``i`` continues (its text may have
    changed), or ``None`` for a new bullet; ``gone`` lists the saved bullets no line
    continues, in order.
    """

    kept: tuple[int | None, ...]
    gone: tuple[int, ...]


def match_lines(saved: Sequence[str], typed: Sequence[str]) -> Matching:
    """Match the lines ``typed`` now against the bullets ``saved`` before, keeping order.

    Unchanged lines keep their bullets; where lines changed, they take the bullets they
    replaced one for one, in order, and any left over are new, or gone.
    """
    kept: list[int | None] = [None] * len(typed)
    gone: list[int] = []
    matcher = SequenceMatcher(None, list(saved), list(typed), autojunk=False)
    for _, saved_from, saved_to, typed_from, typed_to in matcher.get_opcodes():
        pairs = min(saved_to - saved_from, typed_to - typed_from)
        for offset in range(pairs):
            kept[typed_from + offset] = saved_from + offset
        gone.extend(range(saved_from + pairs, saved_to))
    return Matching(tuple(kept), tuple(gone))
