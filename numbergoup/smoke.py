"""A quick check that an installed copy works: ``NumberGoUp --smoke-test [report]``.

It makes a profile in a throwaway folder, locks and unlocks it, opens the main
window off screen, then closes everything. The desktop bundles run it after
they're built (``tools/build_desktop.py``), so a bundle missing a package, a Qt
plugin or the app's own data files fails there rather than on someone's computer.

A windowed app has no console on Windows, so the result also goes to ``report``
when given. The exit code is 0 when everything worked.
"""

from __future__ import annotations

import os
import sys
import tempfile
import traceback
from collections.abc import Callable
from pathlib import Path

from numbergoup.domain.about import title_text

FLAG = "--smoke-test"
PASSWORD = "correct horse battery"  # noqa: S105 - a throwaway profile's password
QT_PLATFORM_ENV = "QT_QPA_PLATFORM"


def smoke_report(argv: list[str]) -> Path | None:
    """Return where ``argv`` asks the smoke test's report to go (None: nowhere)."""
    at = argv.index(FLAG)
    return Path(argv[at + 1]) if len(argv) > at + 1 else None


def check(folder: Path) -> list[str]:
    """Run the checks with profiles in ``folder``; return what was done, step by step.

    Raises whatever goes wrong.
    """
    # Imported here: when one of these is missing, that's what the test reports.
    from numbergoup.profiles import ProfileStore  # noqa: PLC0415 - imported once the packages are checked
    from numbergoup.service.book import Book  # noqa: PLC0415 - imported once the packages are checked
    from numbergoup.ui_qt.smoke import open_and_close  # noqa: PLC0415 - imported once the packages are checked

    done = [title_text()]
    store = ProfileStore(folder)
    database, _code = store.create("Smoke", PASSWORD)
    database.close()
    profile_id = store.profiles()[0].id
    book = Book(store.unlock(profile_id, PASSWORD))
    done.append(f"made and unlocked a profile ({len(book.tasks.daily())} everyday tasks)")
    done.append(f"opened and closed the main window ({open_and_close(book)})")
    return done


def run(argv: list[str], *, checks: Callable[[Path], list[str]] = check) -> int:
    """Run the smoke test; return the exit code (0 when it all worked)."""
    os.environ.setdefault(QT_PLATFORM_ENV, "offscreen")  # nothing shows on screen
    os.environ.setdefault("NUMBERGOUP_SILENT", "1")
    try:
        with tempfile.TemporaryDirectory(prefix="numbergoup-smoke-") as folder:
            lines = checks(Path(folder))
        lines.append("OK")
        code = 0
    except Exception:  # noqa: BLE001 - any failure is the report
        lines = ["FAILED", traceback.format_exc()]
        code = 1
    text = "\n".join(lines) + "\n"
    report = smoke_report(argv)
    if report is not None:
        report.write_text(text, encoding="utf-8")
    if sys.stdout is not None:  # a windowed app on Windows has none
        sys.stdout.write(text)
    return code
