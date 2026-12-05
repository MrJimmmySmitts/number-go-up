"""A theme's colours, by name, and blending two of them (no toolkit).

Drawing code asks a :class:`Palette` for its colours by role (``surface``,
``text``, ``primary``, ...), so the same drawing suits a light or a dark theme.
Colours are ``#RRGGBB`` strings, which every toolkit reads.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    """The named colours of one theme (an app fills one in for each of its themes)."""

    name: str
    bg: str
    surface: str
    raised: str
    field: str
    track: str
    border: str
    shadow: str
    text: str
    muted: str
    faint: str
    hover: str
    primary: str
    primary_hover: str
    on_primary: str
    primary_soft: str
    green: str
    amber: str
    purple: str
    red: str


def mix(base: str, other: str, amount: float) -> str:
    """Return ``base`` blended toward ``other`` by ``amount`` (0 to 1)."""
    start = [int(base[index : index + 2], 16) for index in (1, 3, 5)]
    end = [int(other[index : index + 2], 16) for index in (1, 3, 5)]
    return "#" + "".join(
        f"{round(low + (high - low) * amount):02X}" for low, high in zip(start, end, strict=True)
    )
