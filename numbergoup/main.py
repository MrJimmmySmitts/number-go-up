"""Start-up: check the needed packages are installed, then open the Qt UI."""

from __future__ import annotations

import contextlib
import ctypes
import importlib.util
import sys
from collections.abc import Sequence
from pathlib import Path

from numbergoup import smoke
from numbergoup.domain.constants import APP_NAME
from numbergoup.smoke import FLAG
from numbergoup.storage.files import default_data_dir

# The import name each needed package has, and the pip package that provides it.
PACKAGES = {"cryptography": "cryptography", "PySide6": "PySide6-Essentials"}
# The libraries from alloworld-kits and the games of their own (import name to the name shown);
# not on PyPI, so pip installs them from the app's requirements file, which pins each release.
LIBRARY_NAMES = (
    "arcadekit", "sketchkit", "sealbox", "arcadeshell", "theforge", "greenhouse", "magicallocks",
    "expeditions", "dungeondelve", "arcanesupplies",
)  # fmt: skip
LIBRARIES = {name: name for name in LIBRARY_NAMES}
REQUIREMENTS = "requirements/app.txt"


def missing_packages(needed: dict[str, str]) -> list[str]:
    """Return the pip names of the packages in ``needed`` that aren't installed."""
    return [pip for name, pip in needed.items() if importlib.util.find_spec(name) is None]


def missing_message(packages: Sequence[str]) -> str:
    """Return what to tell someone missing ``packages`` (pip names, or libraries' names).

    A missing library is installed with everything else from :data:`REQUIREMENTS`.
    """
    names = " and ".join(f"'{name}'" for name in packages)
    if any(name in LIBRARIES for name in packages):
        where, install = " in the folder the app is in", f"-r {REQUIREMENTS}"
    else:
        where, install = "", " ".join(packages)
    return (
        f"{APP_NAME} needs {names} to run.\n\n"
        f"Install by running this in a terminal{where}, then start the app again:\n\n"
        f"    python -m pip install {install}"
    )


def show_plain_error(text: str) -> None:
    """Report a start-up problem without Qt (it may be what's missing)."""
    if sys.platform == "win32":
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10)  # MB_ICONERROR
            return
    if sys.stderr is not None:  # a bundled, windowed app has none
        print(text, file=sys.stderr)  # noqa: T201 - no window to show it in


def run_qt(folder: Path) -> int:
    """Open the Qt UI on the profiles in ``folder``; return the exit code."""
    missing = missing_packages(PACKAGES | LIBRARIES)
    if missing:
        show_plain_error(missing_message(missing))
        return 1
    # Imported here so missing packages are reported rather than crash.
    from numbergoup.ui_qt.main import run  # noqa: PLC0415 - imported once the packages are checked

    return run(folder)


def main(argv: list[str] | None = None) -> int:
    """Open Number Go Up; return the exit code.

    ``--smoke-test [report]`` instead checks this copy works, with a throwaway
    profile (see :mod:`numbergoup.smoke`).
    """
    argv = sys.argv[1:] if argv is None else argv
    if FLAG in argv:
        return smoke.run(argv)
    try:
        folder = default_data_dir()
    except OSError as error:
        show_plain_error(f"{APP_NAME} couldn't open its data folder.\n\n{error}")
        return 1
    return run_qt(folder)
