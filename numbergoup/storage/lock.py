"""The lock that shows a profile is open, so it opens in only one window at a time.

An operating-system file lock (``msvcrt`` on Windows, ``flock`` elsewhere) on the
profile's ``open.lock``: the system lets it go when the process ends, so a crash
never leaves a profile locked.
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path
from typing import IO

from numbergoup.domain.errors import UserError

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl


class ProfileInUseError(UserError):
    """The profile is already open, in another window or another run of the app."""


class ProfileLock:
    """An OS file lock showing a profile is open; released when the process ends, too."""

    def __init__(self, path: Path) -> None:
        """Take the lock at ``path``, or raise :class:`ProfileInUseError` if it's held."""
        self._handle: IO[bytes] | None = path.open("a+b")
        try:
            self._lock(self._handle)
        except OSError as error:
            self._handle.close()
            self._handle = None
            raise ProfileInUseError("This profile is already open in another window.") from error

    @staticmethod
    def _lock(handle: IO[bytes]) -> None:
        handle.seek(0)
        if sys.platform == "win32":
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def release(self) -> None:
        """Let the profile be opened again."""
        handle, self._handle = self._handle, None
        if handle is None:
            return
        with contextlib.suppress(OSError):
            handle.seek(0)
            if sys.platform == "win32":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
