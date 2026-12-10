"""The desktop's Animations level: what's stored, or what Windows asks for.

The level is one value for the whole window, read by every animation as it starts,
so it lives here rather than being handed to each widget: the window sets it when it
builds and when Settings changes it.
"""

from __future__ import annotations

import ctypes
import sys

from numbergoup.motion import MOTION_SETTING, Motion, motion_named
from numbergoup.service.book import Book

_SPI_GETCLIENTAREAANIMATION = 0x1042  # Windows' "Animation effects" switch

_current = [Motion.FULL]  # the window's one level, read by each animation as it starts


def level() -> Motion:
    """Return how much the window animates now."""
    return _current[0]


def set_level(motion: Motion) -> None:
    """Make every animation from now on run at ``motion``."""
    _current[0] = motion


def system_default() -> Motion:
    """Return Reduced if Windows' "Animation effects" is off, else Full."""
    if sys.platform != "win32":
        return Motion.FULL
    on = ctypes.c_int(1)
    try:
        read = ctypes.windll.user32.SystemParametersInfoW(  # type: ignore[attr-defined]
            _SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(on), 0
        )
    except (AttributeError, OSError):
        return Motion.FULL
    return Motion.FULL if not read or on.value else Motion.REDUCED


def stored_level(book: Book) -> Motion:
    """Return the level ``book`` stores for this device, or the system's."""
    return motion_named(book.setting(MOTION_SETTING, ""), system_default())
