"""The legacy Taproom: the coin its ledger entries still add (no toolkit).

Older versions had a Taproom that earned **takings** over time and sold
**upgrades** for coin. Both are gone, but what profiles did with them stays in
their coin: takings collected are kept, coin spent on upgrades stays spent.
These rules are frozen as those versions left them, so every device works the
same balance out of the same entries:

* ``found`` - the Taproom opened (the earliest one counts);
* ``collect`` - takings collected, with the ``rate`` and cap (``hours``) then.
  What each collection brought is worked out from the time since the one
  before it (in the order every device agrees on), so two devices collecting
  the same hours before they sync are paid once;
* ``upgrade`` - an upgrade bought, with its ``price``. Only the first of each
  counts, and only the upgrades last sold (:data:`UPGRADE_KEYS`): coin paid for
  ones withdrawn earlier was given back then;
* ``buy`` - a room bought, from versions before that. It's ignored, so the coin
  paid for rooms is back.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from numbergoup.games.ledger import Entry

GAME = "taproom"
FOUND = "found"
COLLECT = "collect"
UPGRADE = "upgrade"

CAP_HOURS = 8
"""The hours' takings a collection was paid for when its entry doesn't say."""

UPGRADE_KEYS = frozenset({"barrels", "cellar", "taps", "lanterns"})
"""The upgrades the Taproom last sold: what was paid for these stays spent."""


def takings(since: datetime, until: datetime, rate: float, cap_hours: float = CAP_HOURS) -> int:
    """Return the takings earned between two moments at ``rate``, up to ``cap_hours``' worth."""
    hours = (until - since) / timedelta(hours=1)
    return int(min(max(hours, 0.0), cap_hours) * rate)


def _number(data: dict[str, Any], key: str) -> float:
    value = data.get(key, 0)
    return float(value) if isinstance(value, int | float) and value >= 0 else 0.0


def taproom_coin(entries: list[Entry]) -> int:
    """Return the coin the Taproom's ``entries`` add: takings collected, less upgrades bought.

    ``entries`` may be in any order, from any device; other games' are skipped.
    """
    ordered = sorted((e for e in entries if e.game == GAME), key=lambda e: e.order)
    founded = next((e.at for e in ordered if e.action == FOUND), None)
    bought: set[str] = set()
    coin = 0
    last: datetime | None = None
    for entry in ordered:
        if entry.action == UPGRADE:
            key = entry.data.get("upgrade")
            if isinstance(key, str) and key in UPGRADE_KEYS and key not in bought:
                bought.add(key)
                coin -= int(_number(entry.data, "price"))
        elif entry.action == COLLECT:
            since = last or founded
            if since is not None:
                hours = _number(entry.data, "hours") or CAP_HOURS
                coin += takings(since, entry.at, _number(entry.data, "rate"), hours)
            last = entry.at
    return coin
