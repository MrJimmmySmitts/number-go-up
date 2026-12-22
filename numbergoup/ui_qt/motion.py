"""The desktop's Animations level: what's stored, or what the system asks for.

The level is one value for the whole window, read by every animation as it starts,
so it lives here rather than being handed to each widget: the window sets it when it
builds and when Settings changes it.
"""

from __future__ import annotations

import contextlib
import ctypes
import subprocess
import sys

from numbergoup.motion import MEDIUM_MS, MOTION_SETTING, Motion, duration, motion_named, moves
from numbergoup.service.book import Book

_SPI_GETCLIENTAREAANIMATION = 0x1042  # Windows' "Animation effects" switch
_MAC_DEFAULTS = "/usr/bin/defaults"  # macOS's settings reader, by its full path
_MAC_REDUCE_MOTION = ("read", "com.apple.universalaccess", "reduceMotion")
_MAC_SECONDS = 2.0

_current = [Motion.FULL]  # the window's one level, read by each animation as it starts


def level() -> Motion:
    """Return how much the window animates now."""
    return _current[0]


def set_level(motion: Motion) -> None:
    """Make every animation from now on run at ``motion``."""
    _current[0] = motion


def glide_ms() -> int:
    """Return how long a move from one place to another takes now (0: it jumps there)."""
    return duration(MEDIUM_MS, level()) if moves(level()) else 0


def system_default(platform: str = sys.platform) -> Motion:
    """Return Reduced if the system asks for less motion, else Full.

    Windows asks with "Animation effects" off, a Mac with Accessibility's "Reduce
    motion" on; anything else, or a setting that can't be read, is Full.
    """
    if platform == "win32":
        return _windows_default()
    if platform == "darwin":
        return _mac_default()
    return Motion.FULL


def _windows_default() -> Motion:
    """Return Reduced if Windows' "Animation effects" is off, else Full."""
    on = ctypes.c_int(1)
    try:
        read = ctypes.windll.user32.SystemParametersInfoW(  # type: ignore[attr-defined]
            _SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(on), 0
        )
    except (AttributeError, OSError):
        return Motion.FULL
    return Motion.FULL if not read or on.value else Motion.REDUCED


def _mac_default() -> Motion:
    """Return Reduced if the Mac's "Reduce motion" is on, else Full."""
    answer = ""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        # The system's own program, by its full path, with fixed arguments.
        answer = subprocess.run(  # noqa: S603 - a fixed system program and arguments, no shell
            [_MAC_DEFAULTS, *_MAC_REDUCE_MOTION],
            capture_output=True,
            text=True,
            timeout=_MAC_SECONDS,
            check=False,
        ).stdout.strip()
    return Motion.REDUCED if answer == "1" else Motion.FULL


def stored_level(book: Book) -> Motion:
    """Return the level ``book`` stores for this device, or the system's."""
    return motion_named(book.setting(MOTION_SETTING, ""), system_default())
