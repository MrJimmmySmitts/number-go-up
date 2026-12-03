"""How a carousel splits its row into pages (no toolkit): plain arithmetic, easy to test.

A page is as many items as fit in the focused centre, with a strip at each edge
(the "peek") left over to show a faded glimpse of the pages either side. The
focused items are centred in the space between the peeks.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Paging:
    """How a row is paged at one width."""

    per_page: int  # items on each page
    pages: int
    margin: int  # where the focused page starts, from the left edge (0 when not paged)
    focus: int  # the width the focused items take

    @property
    def paged(self) -> bool:
        """Return whether there's more than one page."""
        return self.pages > 1


def plan(view: int, widths: list[int], spacing: int, peek: int) -> Paging:
    """Return how ``widths`` (the items, in order) page in a view ``view`` pixels wide.

    Everything fits on one page when the whole row fits the view; otherwise each
    page holds as many items as fit between two ``peek``-wide edges, sized by the
    first item (the cards are all one width).
    """
    count = len(widths)
    total = sum(widths) + spacing * max(count - 1, 0)
    if count <= 1 or total <= view:
        return Paging(per_page=max(count, 1), pages=1, margin=0, focus=total)
    step = widths[0] + spacing
    room = max(view - 2 * peek, widths[0])
    per_page = max(1, (room + spacing) // step)
    focus = per_page * step - spacing
    margin = peek + max(0, (view - 2 * peek - focus) // 2)
    return Paging(per_page=per_page, pages=math.ceil(count / per_page), margin=margin, focus=focus)


def page_offset(paging: Paging, widths: list[int], spacing: int, page: int) -> int:
    """Return how far to scroll so ``page`` (clamped) starts at the paging's margin."""
    page = min(max(page, 0), paging.pages - 1)
    first = page * paging.per_page
    return sum(widths[:first]) + spacing * first


def page_of(paging: Paging, item: int) -> int:
    """Return the page that shows item number ``item``."""
    return min(max(item, 0) // paging.per_page, paging.pages - 1)
