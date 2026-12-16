"""Milestones: a streak reaching a mark, or a number going up past one (no toolkit).

A streak is announced on its second day (it's begun) and at each mark after
(:data:`DAY_MARKS`, :data:`WEEK_MARKS` for a weekly duty's weeks); a total (tasks done,
words written ...) at each of :data:`COUNT_MARKS`. Each milestone has a size, the
fanfare it gets (:class:`Size`): the further up the marks, the bigger.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum

DAY_MARKS = (2, 3, 7, 14, 30, 50, 100, 200, 365, 500, 1000)
"""The days a streak is announced at."""
WEEK_MARKS = (2, 4, 8, 12, 26, 52, 104)
"""The weeks a weekly duty's streak is announced at."""
COUNT_MARKS = (
    10, 25, 50, 100, 250, 500, 1_000, 2_500, 5_000, 10_000, 25_000, 50_000, 100_000,
    250_000, 500_000, 1_000_000,
)  # fmt: skip
"""The totals a number going up is announced at."""


class Size(IntEnum):
    """How big a milestone's fanfare is."""

    SMALL = 1  # a pop-up that goes by itself, a few more coins
    BIG = 2  # a pop-up that goes by itself, a shower of coins
    HUGE = 3  # a pop-up that stays until it's put away


DAY_SIZES = ((365, Size.HUGE), (30, Size.BIG))
WEEK_SIZES = ((52, Size.HUGE), (12, Size.BIG))
COUNT_SIZES = ((100_000, Size.HUGE), (1_000, Size.BIG))


@dataclass(frozen=True)
class Milestone:
    """One milestone reached: what's said, and its fanfare."""

    text: str
    size: Size
    streak: bool = False
    """Whether it's a streak's (else a total's)."""


def crossed(before: int, after: int, marks: Sequence[int]) -> int | None:
    """Return the highest of ``marks`` that ``before`` was under and ``after`` reached."""
    return max((mark for mark in marks if before < mark <= after), default=None)


def _size(mark: int, sizes: Sequence[tuple[int, Size]]) -> Size:
    return next((size for least, size in sizes if mark >= least), Size.SMALL)


def streak_milestone(
    name: str, before: int, after: int, *, weeks: bool = False, begins: bool = True
) -> Milestone | None:
    """Return the milestone a streak called ``name`` reached going from ``before`` to ``after``.

    ``name`` is what's streaking, such as ``Day streak`` or a task's title. Without
    ``begins``, its first mark (a streak begun) isn't one.
    """
    marks, sizes, unit = (
        (WEEK_MARKS, WEEK_SIZES, "week") if weeks else (DAY_MARKS, DAY_SIZES, "day")
    )
    mark = crossed(before, after, marks)
    if mark is None:
        return None
    if mark == marks[0] and not begins:
        return None
    if mark == marks[0]:
        return Milestone(f"{name}: a streak begins, {mark} {unit}s running", Size.SMALL, True)
    return Milestone(f"{name}: {mark} {unit}s running", _size(mark, sizes), True)


def count_milestone(name: str, before: int, after: int, least: int = 0) -> Milestone | None:
    """Return the milestone a total called ``name`` reached going from ``before`` to ``after``.

    ``name`` is what's counted, plural: ``tasks done``, ``words written``. Marks under
    ``least`` aren't milestones (a click or a key is too small to cheer the tenth of).
    """
    mark = crossed(before, after, [mark for mark in COUNT_MARKS if mark >= least])
    if mark is None:
        return None
    return Milestone(f"{mark:,} {name}", _size(mark, COUNT_SIZES))
