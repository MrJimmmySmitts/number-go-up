"""The app's own pictures, pixel art in ``data/`` (no toolkit): the coin and the games' icons.

Both UIs draw them: the desktop from :func:`picture_path` (rich text names a file) or
the PNG's bytes, the phone from the bytes. They're drawn crisp at whole multiples of
their size and smoothed when shrunk.
"""

from __future__ import annotations

from functools import cache
from importlib import resources
from pathlib import Path

COIN = "coin"
"""The coin (32 px), wherever coin shows."""
MAGICAL_LOCK = "magical-lock"
"""Magical Locks' icon (64 px)."""
PICTURES = (COIN, MAGICAL_LOCK)


def picture_path(name: str) -> Path:
    """Return the file holding picture ``name`` (one of :data:`PICTURES`)."""
    if name not in PICTURES:
        raise ValueError(f"No picture called {name!r}")
    return Path(str(resources.files("numbergoup").joinpath("data", f"{name}.png")))


@cache
def picture_png(name: str) -> bytes:
    """Return picture ``name``'s PNG (one of :data:`PICTURES`)."""
    return picture_path(name).read_bytes()
