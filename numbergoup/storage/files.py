"""Where data lives, and writing files safely and privately."""

from __future__ import annotations

import contextlib
import os
import sys
import time
from pathlib import Path

from numbergoup.domain.constants import DATA_FOLDER_NAME


def default_data_dir() -> Path:
    """Return the folder Number Go Up saves to on this platform."""
    override = os.environ.get("NUMBERGOUP_DATA_DIR")
    if override:
        return Path(override)
    return platform_data_dir(DATA_FOLDER_NAME)


def platform_data_dir(folder: str) -> Path:
    """Return this platform's usual per-user data folder named ``folder``."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home()) / folder
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / folder
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / folder.lower()


def write_atomically(path: Path, data: bytes) -> None:
    """Replace ``path`` with ``data`` so a crash leaves either the old or the new file."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    for attempt in range(5):
        try:
            os.replace(temporary, path)
            break
        except PermissionError:
            # Windows briefly refuses while a virus scanner or indexer has the file open.
            if attempt == 4:
                raise
            time.sleep(0.05 * (attempt + 1))
    restrict_permissions(path)


def restrict_permissions(path: Path) -> None:
    """Make a file or folder private to the current user, where the OS supports it.

    Windows already keeps ``%APPDATA%`` per-user, so this only acts on macOS/Linux.
    """
    if os.name == "posix":
        with contextlib.suppress(OSError):
            path.chmod(0o700 if path.is_dir() else 0o600)
