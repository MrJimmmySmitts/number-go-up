"""Counting what's done in the app itself: clicks, keys pressed, times opened (no toolkit).

Each device keeps one row a day of its own counts (see
:mod:`numbergoup.storage.usage`), so two devices never change the same row and
syncing simply brings the other's rows across; a total is the sum of every row.
Only how many is kept: never which keys, what was clicked or where.

Counts read from a row are checked (:func:`read_counts`): a row comes from another
device, so anything that isn't a known counter with a whole number in range is left out.
"""

from __future__ import annotations

import json
from collections.abc import Mapping

CLICKS = "clicks"
KEYS = "keys"
OPENS = "opens"
MINUTES = "minutes"
VISITS = "visits"

COUNTERS: dict[str, str] = {
    CLICKS: "clicks",
    KEYS: "keys pressed",
    OPENS: "times opened",
    MINUTES: "minutes open",
    VISITS: "pages opened",
}
"""Every counter, by its key, with what it's called (plural, after a number)."""

LEAST_MARK = {CLICKS: 1_000, KEYS: 1_000, MINUTES: 100}
"""The smallest total a counter's milestone is at (else the first of the marks): a click,
a key or a minute is too small a thing to cheer the tenth of."""

MOST = 10**9
"""More than any day could hold: a count above it is damaged."""


def read_counts(text: object) -> dict[str, int]:
    """Return the counts a row holds as JSON (``{}`` if it's damaged), only known counters."""
    try:
        raw = json.loads(text) if isinstance(text, str) else None
    except ValueError:
        return {}
    if not isinstance(raw, dict):
        return {}
    return {
        key: value
        for key, value in raw.items()
        if key in COUNTERS
        and isinstance(value, int)
        and not isinstance(value, bool)
        and 0 <= value <= MOST
    }


def counts_text(counts: Mapping[str, int]) -> str:
    """Return ``counts`` as a row keeps them (known counters only, in a fixed order)."""
    return json.dumps({key: int(counts[key]) for key in COUNTERS if counts.get(key)})


def added(first: Mapping[str, int], second: Mapping[str, int]) -> dict[str, int]:
    """Return ``first`` and ``second`` added together, counter by counter (capped at MOST)."""
    return {
        key: min(first.get(key, 0) + second.get(key, 0), MOST)
        for key in COUNTERS
        if first.get(key, 0) + second.get(key, 0)
    }
