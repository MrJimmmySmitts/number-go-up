"""Start-up: check the needed packages are installed, then open the Qt UI."""

from __future__ import annotations

import contextlib
import ctypes
import importlib.util
import sys
from collections.abc import Sequence
from pathlib import Path

from numbergoup.domain.constants import APP_NAME
from numbergoup.storage.files import default_data_dir

# The import name each needed package has, and the pip package that provides it.
PACKAGES = {"cryptography": "cryptography", "PySide6": "PySide6-Essentials"}


def missing_packages(needed: dict[str, str]) -> list[str]:
    """Return the pip names of the packages in ``needed`` that aren't installed."""
    return [pip for name, pip in needed.items() if importlib.util.find_spec(name) is None]


def missing_message(packages: Sequence[str]) -> str:
    """Return what to tell someone missing ``packages``."""
    names = " and ".join(f"'{name}'" for name in packages)
    return (
        f"{APP_NAME} needs {names} to run.\n\n"
        "Install by running this in a terminal, then start the app again:\n\n"
        f"    python -m pip install {' '.join(packages)}"
    )


def show_plain_error(text: str) -> None:
    """Report a start-up problem without Qt (it may be what's missing)."""
    if sys.platform == "win32":
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10)  # MB_ICONERROR
            return
    print(text, file=sys.stderr)  # noqa: T201 - no window to show it in


def run_qt(folder: Path) -> int:
    """Open the Qt UI on the profiles in ``folder``; return the exit code."""
    missing = missing_packages(PACKAGES)
    if missing:
        show_plain_error(missing_message(missing))
        return 1
    # Imported here so missing packages are reported rather than crash.
    from numbergoup.ui_qt.main import run  # noqa: PLC0415

    return run(folder)


def main() -> int:
    """Open Number Go Up; return the exit code."""
    try:
        folder = default_data_dir()
    except OSError as error:
        show_plain_error(f"{APP_NAME} couldn't open its data folder.\n\n{error}")
        return 1
    return run_qt(folder)
