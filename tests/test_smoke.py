"""Tests for ``--smoke-test``, the check each desktop bundle runs on itself."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup import main as start_up
from numbergoup import smoke
from numbergoup.vault import ScryptCost

try:
    import PySide6
except ImportError:  # the Qt UI is optional
    PySide6 = None  # type: ignore[assignment]

QUICK = ScryptCost(n=2**10)


class SmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.report = Path(self._dir.name) / "smoke.txt"

    @unittest.skipIf(PySide6 is None, "PySide6 isn't installed")
    def test_the_real_checks_pass_here(self) -> None:
        from numbergoup.profiles import ProfileStore

        real = ProfileStore.__init__

        def quick(store: ProfileStore, folder: Path, **_kwargs: object) -> None:
            real(store, folder, cost=QUICK)

        with (
            mock.patch.object(ProfileStore, "__init__", quick),
            mock.patch.object(sys, "stdout", io.StringIO()) as shown,
        ):
            self.assertEqual(smoke.run([smoke.FLAG, str(self.report)]), 0)
        text = self.report.read_text(encoding="utf-8")
        self.assertEqual(text, shown.getvalue())
        self.assertIn("Number Go Up", text)
        self.assertIn("opened and closed the main window", text)
        self.assertTrue(text.endswith("OK\n"))

    def test_a_failure_is_reported_with_its_traceback(self) -> None:
        def broken(_folder: Path) -> list[str]:
            raise ImportError("No module named 'PySide6.QtSvg'")

        with mock.patch.object(sys, "stdout", None):  # a windowed app has no console
            self.assertEqual(smoke.run([smoke.FLAG, str(self.report)], checks=broken), 1)
        text = self.report.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("FAILED"))
        self.assertIn("PySide6.QtSvg", text)

    def test_the_report_is_optional_and_the_folder_is_thrown_away(self) -> None:
        folders: list[Path] = []

        def fine(folder: Path) -> list[str]:
            folders.append(folder)
            return ["fine"]

        with mock.patch.object(sys, "stdout", io.StringIO()) as shown:
            self.assertEqual(smoke.run([smoke.FLAG], checks=fine), 0)
        self.assertEqual(shown.getvalue(), "fine\nOK\n")
        self.assertFalse(folders[0].exists())
        self.assertIsNone(smoke.smoke_report(["--smoke-test"]))
        self.assertEqual(smoke.smoke_report(["--smoke-test", "r.txt"]), Path("r.txt"))

    def test_main_runs_it_instead_of_the_app(self) -> None:
        with (
            mock.patch.object(start_up.smoke, "run", return_value=0) as run,
            mock.patch.object(start_up, "run_qt") as qt,
        ):
            self.assertEqual(start_up.main(["--smoke-test", "r.txt"]), 0)
        run.assert_called_once_with(["--smoke-test", "r.txt"])
        qt.assert_not_called()

    def test_a_windowed_app_without_stderr_still_reports_quietly(self) -> None:
        with (
            mock.patch.object(start_up.sys, "platform", "linux"),
            mock.patch.object(start_up.sys, "stderr", None),
        ):
            start_up.show_plain_error("No cryptography")  # nowhere to say it; no crash


if __name__ == "__main__":
    unittest.main()
