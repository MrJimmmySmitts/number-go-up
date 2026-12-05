"""Check each library works as a package on its own: ``python tools/test_packages.py [name...]``.

The other tests use the libraries installed editable from their folders, which
can hide a packaging mistake (a module or py.typed left out of the wheel, a
dependency not declared, an import of something from this repository). For
each library this builds its wheel, installs it into a new, empty virtual
environment (with its declared dependencies and pytest, nothing else), and
runs a copy of its tests there, away from its source. Tests of an optional
back end skip, as its toolkit isn't installed. Exits 1 if any library fails.

It needs the internet (pip fetches the dependencies) and takes a minute or two.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBS = ROOT / "libs"
PYTEST = "pytest==9.0.3"  # (as requirements/dev.txt)


def run(*command: str | Path, cwd: Path | None = None) -> None:
    """Run ``command``, raising if it fails (its output goes to the console)."""
    subprocess.run([str(part) for part in command], cwd=cwd, check=True)  # noqa: S603


def venv_python(venv: Path) -> Path:
    """Return the Python of the virtual environment at ``venv``."""
    return venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def missing_from(wheel: Path, name: str) -> list[str]:
    """Return the library's files that its wheel leaves out (modules and ``py.typed``)."""
    source = LIBS / name / "src"
    wanted = {
        path.relative_to(source).as_posix()
        for path in source.rglob("*")
        if path.suffix == ".py" or path.name == "py.typed"
    }
    with zipfile.ZipFile(wheel) as archive:
        packed = set(archive.namelist())
    return sorted(wanted - packed)


def check(name: str, work: Path) -> bool:
    """Build, install and test the library ``name`` in ``work``; return whether it passed."""
    print(f"== {name}", flush=True)
    wheels = work / "wheels"
    run(sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", wheels, LIBS / name)
    wheel = next(wheels.glob(f"{name}-*.whl"))
    missing = missing_from(wheel, name)
    if missing:
        print(f"{wheel.name} leaves out: {', '.join(missing)}")
        return False
    venv = work / "venv"
    run(sys.executable, "-m", "venv", venv)
    python = venv_python(venv)
    run(python, "-m", "pip", "install", "-q", "--disable-pip-version-check", wheel, PYTEST)
    tests = work / "tests"
    shutil.copytree(LIBS / name / "tests", tests)
    try:
        run(python, "-m", "pytest", "-q", "-p", "no:cacheprovider", tests, cwd=work)
    except subprocess.CalledProcessError:
        return False
    return True


def main(argv: list[str]) -> int:
    names = argv or sorted(path.parent.name for path in LIBS.glob("*/pyproject.toml"))
    failed = []
    for name in names:
        with tempfile.TemporaryDirectory(prefix=f"{name}-") as folder:
            try:
                passed = check(name, Path(folder))
            except subprocess.CalledProcessError as error:
                print(f"{name}: {error}")
                passed = False
        if not passed:
            failed.append(name)
    print(f"Failed: {', '.join(failed)}" if failed else "Every library works as a package.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
