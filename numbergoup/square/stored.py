"""The Town Square's layout in the profile's settings: written as JSON, read back with care.

Format 4 places each kind of panel at most once, and lists the kinds there were
when it was saved (``seen``), so a panel taken away stays away while one added
to the app since is put in. Older formats are read and moved on:

- Format 3 named each panel, so a kind could be placed more than once: the first
  of each kind is kept and the copies are dropped.
- Format 2 had daily tasks, weekly duties and challenges as panels of their own:
  the first of them becomes the Bounty Board.
- In both, the Add tasks panel (``routine``) is dropped, leaving its cells empty:
  the Bounty Board does its work now.

Format 1 (a 4 by 6 grid with eight sizes), or anything broken, reads as the default.

A narrow window's layout is stored the same way, with ``columns`` saying its grid is
two columns wide; one stored without it is four.
"""

from __future__ import annotations

import json
from typing import Any

from numbergoup.square.arrange import default_for, with_every_panel
from numbergoup.square.layout import COLUMNS, Layout, PanelKind, Placement, Size, make

FORMAT = 4
OLDER_FORMATS = (2, 3)
BOARD_VIEWS = ("daily", "duties", "challenges")
"""The board's old views, which were each a panel of their own in format 2."""
ADD_TASKS = "routine"
"""The Add tasks panel's key: the Bounty Board took it over."""
MOST_PANELS = 48  # a grid of 4 by 12 cells holds no more


def to_text(layout: Layout) -> str:
    """Return ``layout`` as JSON, for the profile's settings."""
    panels = [
        {"panel": p.kind.key, "column": p.column, "row": p.row, "size": p.size.key} for p in layout
    ]
    seen = [kind.key for kind in PanelKind]
    data = {"format": FORMAT, "panels": panels, "seen": seen}
    if layout.columns != COLUMNS:
        data["columns"] = layout.columns
    return json.dumps(data, separators=(",", ":"))


def _placement(item: Any) -> Placement | None:
    """Read one stored panel; ``None`` for the Add tasks panel (errors if it's wrong)."""
    key = str(item["panel"])
    if key == ADD_TASKS:
        return None
    kind = PanelKind.BOARD if key in BOARD_VIEWS else PanelKind.from_key(key)
    size = Size[str(item["size"]).upper()]
    return Placement(kind, int(item["column"]), int(item["row"]), size)


def _singles(items: list[Any]) -> list[Placement]:
    """Return the stored panels, the first of each kind only."""
    found: dict[PanelKind, Placement] = {}
    for item in items:
        placement = _placement(item)
        if placement is not None:
            found.setdefault(placement.kind, placement)
    return list(found.values())


def _seen(data: dict[str, Any], format_: object) -> frozenset[PanelKind]:
    """Return the kinds a format 4 layout was saved with (none for older ones)."""
    if format_ != FORMAT:
        return frozenset()
    keys = data.get("seen")
    if not isinstance(keys, list):
        return frozenset()
    return frozenset(kind for kind in PanelKind if kind.key in keys)


def parse(text: object, columns: int = COLUMNS, fallback: Layout | None = None) -> Layout:
    """Read a stored layout for a grid ``columns`` wide.

    Anything missing, broken, too old or for another grid gives ``fallback`` (a new
    profile's layout if none). A kind of panel added since the layout was saved is put
    in (see :func:`~numbergoup.square.arrange.with_every_panel`).
    """
    fallback = fallback or default_for(columns)
    if not isinstance(text, str) or not text:
        return fallback
    try:
        data = json.loads(text)
        format_ = data.get("format")
        panels = data["panels"]
        if format_ != FORMAT and format_ not in OLDER_FORMATS:
            return fallback
        if data.get("columns", COLUMNS) != columns:
            return fallback
        if not isinstance(panels, list) or len(panels) > MOST_PANELS:
            return fallback
        placements = _singles(panels)
        return with_every_panel(make(placements, columns), _seen(data, format_))
    except (ValueError, KeyError, TypeError, AttributeError):
        return fallback
