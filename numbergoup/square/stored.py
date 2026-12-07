"""The Town Square's layout in the profile's settings: written as JSON, read back with care.

Format 3 names each placed panel, so a kind can be placed more than once.
Format 2 had one of each kind, with daily tasks, weekly duties and challenges as
panels of their own; each of those reads as an Adventurer's Board named after
it (``daily``, ``duties``, ``challenges``), which opens on that view. Format 1
(a 4 by 6 grid with eight sizes), or anything broken, reads as the default.
"""

from __future__ import annotations

import json
from typing import Any

from numbergoup.square.arrange import with_every_panel
from numbergoup.square.layout import DEFAULT, Layout, PanelKind, Placement, Size, make

FORMAT = 3
OLD_FORMAT = 2
BOARD_VIEWS = ("daily", "duties", "challenges")
"""The Adventurer's Board's views, which were each a panel of their own in format 2."""
MOST_PANELS = 48  # a grid of 4 by 12 cells holds no more


def to_text(layout: Layout) -> str:
    """Return ``layout`` as JSON, for the profile's settings."""
    panels = [
        {
            "panel": p.kind.key,
            "name": p.name,
            "column": p.column,
            "row": p.row,
            "size": p.size.key,
        }
        for p in layout
    ]
    return json.dumps({"format": FORMAT, "panels": panels}, separators=(",", ":"))


def _placement(item: Any, format_: int) -> Placement:
    """Read one stored panel (``KeyError``, ``ValueError`` or ``TypeError`` if it's wrong)."""
    key = str(item["panel"])
    if format_ == OLD_FORMAT and key in BOARD_VIEWS:
        kind, name = PanelKind.BOARD, key
    else:
        kind = PanelKind.from_key(key)
        name = str(item["name"]) if format_ == FORMAT else kind.key
    size = Size[str(item["size"]).upper()]
    return Placement(kind, int(item["column"]), int(item["row"]), size, name)


def parse(text: object) -> Layout:
    """Read a stored layout; anything missing, broken or too old gives :data:`DEFAULT`.

    A kind of panel added since the layout was saved is put in (see
    :func:`~numbergoup.square.arrange.with_every_panel`).
    """
    if not isinstance(text, str) or not text:
        return DEFAULT
    try:
        data = json.loads(text)
        format_ = data.get("format")
        panels = data["panels"]
        if format_ not in {FORMAT, OLD_FORMAT} or len(panels) > MOST_PANELS:
            return DEFAULT
        return with_every_panel(make(_placement(item, format_) for item in panels))
    except (ValueError, KeyError, TypeError, AttributeError):
        return DEFAULT
