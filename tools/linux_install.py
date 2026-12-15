"""Build the desktop app and install it over this Linux computer's copy: ``task linux``.

    python tools/linux_install.py               # build, smoke test, install
    python tools/linux_install.py --no-install  # build only
    python tools/linux_install.py --open        # start it once it's installed

The Linux side of ``task desktop`` (which runs the Windows installer). It builds
the bundle (``tools/build_desktop.py --bundle-only``: no appimagetool or FUSE
needed), then installs it for this user only, no ``sudo``:

- the program in ``~/.local/lib/number-go-up`` (the old copy swapped out only once
  the new one is fully copied),
- a launcher, ``~/.local/bin/numbergoup``,
- a menu entry, ``~/.local/share/applications/numbergoup.desktop``, with its icon.

Profiles live in ``~/.local/share/numbergoup`` (or ``$XDG_DATA_HOME/numbergoup``),
which installing never touches. Number Go Up must be closed first, so nothing is
lost mid-change: it checks.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "dist" / "bundle" / "NumberGoUp"
PROGRAM = "NumberGoUp"
DESKTOP_FILE = ROOT / "packaging" / "linux" / "numbergoup.desktop"
ICON = ROOT / "numbergoup" / "data" / "icon.png"
NO_INSTALL = "--no-install"
OPEN = "--open"


@dataclass(frozen=True)
class Places:
    """Where this user's copy goes, under their home (and XDG data) folder."""

    program: Path
    """The folder the bundle is copied to."""
    launcher: Path
    menu_entry: Path
    icon: Path

    @classmethod
    def for_user(cls, home: Path, environ: dict[str, str]) -> Places:
        """Return the places for the user whose home is ``home``."""
        data = Path(environ.get("XDG_DATA_HOME") or home / ".local" / "share")
        return cls(
            program=home / ".local" / "lib" / "number-go-up",
            launcher=home / ".local" / "bin" / "numbergoup",
            menu_entry=data / "applications" / "numbergoup.desktop",
            icon=data / "icons" / "hicolor" / "256x256" / "apps" / "numbergoup.png",
        )


def running(proc: Path = Path("/proc")) -> bool:
    """Return whether Number Go Up is running (a process named ``NumberGoUp``)."""
    for comm in proc.glob("[0-9]*/comm"):
        try:
            if comm.read_text(encoding="utf-8").strip() == PROGRAM:
                return True
        except OSError:  # it ended while we looked, or isn't ours to read
            continue
    return False


def menu_entry(template: str, program: Path, icon: Path) -> str:
    """Return the .desktop file's text, starting ``program`` with ``icon``."""
    lines = []
    for line in template.splitlines():
        if line.startswith("Exec="):
            line = f'Exec="{program}"'
        elif line.startswith("Icon="):
            line = f"Icon={icon}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def install(bundle: Path, places: Places) -> Path:
    """Copy ``bundle`` to ``places``, with its launcher and menu entry; return the program.

    The new copy goes beside the old one first, so a failed copy leaves the old app.
    """
    if not (bundle / PROGRAM).is_file():
        raise SystemExit(f"No bundle at {bundle}: build it first.")
    places.program.parent.mkdir(parents=True, exist_ok=True)
    fresh = places.program.with_name(places.program.name + ".new")
    shutil.rmtree(fresh, ignore_errors=True)
    shutil.copytree(bundle, fresh, symlinks=True)
    shutil.rmtree(places.program, ignore_errors=True)
    fresh.rename(places.program)
    program = places.program / PROGRAM
    program.chmod(0o755)

    places.launcher.parent.mkdir(parents=True, exist_ok=True)
    places.launcher.write_text(f'#!/bin/sh\nexec "{program}" "$@"\n', encoding="utf-8")
    places.launcher.chmod(0o755)

    places.icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ICON, places.icon)
    places.menu_entry.parent.mkdir(parents=True, exist_ok=True)
    template = DESKTOP_FILE.read_text(encoding="utf-8")
    places.menu_entry.write_text(menu_entry(template, program, places.icon), encoding="utf-8")
    return program


def build() -> None:
    """Build and smoke-test the bundle (no AppImage)."""
    subprocess.run(  # nosec B603 - this Python running the repository's own build script
        [sys.executable, str(ROOT / "tools" / "build_desktop.py"), "--bundle-only"],
        check=True,
        cwd=ROOT,
    )


def main(arguments: list[str], platform: str = sys.platform) -> int:
    """Build, then install unless ``--no-install``; start it with ``--open``."""
    if not platform.startswith("linux"):
        print("task linux is for Linux: on Windows, task desktop.", file=sys.stderr)
        return 2
    no_install = NO_INSTALL in arguments
    if not no_install and running():
        print(
            "Number Go Up is open. Close it (your profile saves as it closes), then run this again."
        )
        return 1
    build()
    if no_install:
        print(f"Built {BUNDLE} (not installed: {NO_INSTALL}).")
        return 0
    places = Places.for_user(Path.home(), dict(os.environ))
    program = install(BUNDLE, places)
    print(f"Installed Number Go Up in {places.program}.")
    print(f"Start it from your apps menu, or run {places.launcher}.")
    if str(places.launcher.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"({places.launcher.parent} isn't on your PATH, so type the full path there.)")
    print("Your profiles in ~/.local/share/numbergoup are untouched.")
    if OPEN in arguments:
        subprocess.Popen([str(program)], start_new_session=True)  # nosec B603 - the program just installed
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
