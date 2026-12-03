"""How the Observatory looks and reads: its icons, sky colours and the words for charting."""

from __future__ import annotations

from numbergoup.games.observatory import Constellation, Tracing

OBSERVATORY_ICON = "\N{TELESCOPE}"
STAR = "\N{SPARKLES}"
CHARTED = "\N{CHECK MARK}"
HIDDEN = "\N{CRESCENT MOON}"

# The sky is night-dark in either theme.
NIGHT = "#0F1630"
NIGHT_EDGE = "#26305A"
STARLIGHT = "#F4F1DE"
GLOW = "#F2C14E"  # a chosen star, and the lines that belong
MISSED = "#7C86B0"  # a line that doesn't belong, as it fades
SKETCH = "#B9B4E8"  # the faint sketch's lines


def lines_text(tracing: Tracing) -> str:
    """Return how far a tracing has got, such as ``3 of 7 lines``."""
    return f"{len(tracing.drawn)} of {len(tracing.needed)} lines"


def charted_text(constellation: Constellation) -> str:
    """Return what charting ``constellation`` did, such as ``The Fox: +1 coin an hour``."""
    return f"{constellation.label} is in the star chart: {constellation.blessing}."


def count_text(charted: int, total: int) -> str:
    """Return how much of the sky is charted, such as ``2 of 9 constellations charted``."""
    return f"{charted} of {total} constellations charted"
