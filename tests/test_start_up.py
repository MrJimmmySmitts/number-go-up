"""Tests for start-up: opening the Qt UI, and what happens when something is missing."""

from __future__ import annotations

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


class StartUpTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        patcher = mock.patch.object(
            start_up, "default_data_dir", return_value=Path(self._dir.name)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_main_opens_the_qt_ui_on_the_data_folder(self) -> None:
        with mock.patch.object(start_up, "run_qt", return_value=0) as qt:
            self.assertEqual(start_up.main(), 0)
        qt.assert_called_once_with(Path(self._dir.name))

    def test_an_unusable_data_folder_is_reported(self) -> None:
        with (
            mock.patch.object(start_up, "default_data_dir", side_effect=OSError("read-only")),
            mock.patch.object(start_up, "show_plain_error") as shown,
            mock.patch.object(start_up, "run_qt") as qt,
        ):
            self.assertEqual(start_up.main(), 1)
        self.assertIn("read-only", shown.call_args.args[0])
        qt.assert_not_called()

    def test_missing_packages_are_reported_with_the_install_command(self) -> None:
        with (
            mock.patch.object(start_up.importlib.util, "find_spec", return_value=None),
            mock.patch.object(start_up, "show_plain_error") as shown,
        ):
            self.assertEqual(start_up.run_qt(Path(self._dir.name)), 1)
        text = shown.call_args.args[0]
        self.assertIn("python -m pip install -r requirements/app.txt", text, "pins the libraries")
        self.assertIn("'cryptography' and 'PySide6-Essentials'", text)
        self.assertIn("'arcadekit'", text)
        self.assertIn("in the folder the app is in", text, "where the requirements are")
        self.assertNotIn("folder", start_up.missing_message(["cryptography"]))

    def test_a_plain_error_is_a_message_box_on_windows_else_stderr(self) -> None:
        user32 = mock.Mock()
        with (
            mock.patch.object(start_up.sys, "platform", "win32"),
            mock.patch.object(start_up.ctypes, "windll", mock.Mock(user32=user32), create=True),
            mock.patch.object(start_up.sys, "stderr") as stderr,
        ):
            start_up.show_plain_error("No cryptography")
        self.assertEqual(
            user32.MessageBoxW.call_args.args[1:3], ("No cryptography", "Number Go Up")
        )
        stderr.write.assert_not_called()
        with (
            mock.patch.object(start_up.sys, "platform", "linux"),
            mock.patch.object(start_up.sys, "stderr") as stderr,
        ):
            start_up.show_plain_error("No cryptography")
        self.assertIn("No cryptography", "".join(c.args[0] for c in stderr.write.call_args_list))

    def test_on_a_mac_a_plain_error_is_an_alert_with_the_text_as_its_argument(self) -> None:
        with (
            mock.patch.object(start_up.sys, "platform", "darwin"),
            mock.patch.object(start_up.subprocess, "run") as run,
            mock.patch.object(start_up.sys, "stderr") as stderr,
        ):
            start_up.show_plain_error('No "cryptography" end run')
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["/usr/bin/osascript", "-e"])
        self.assertNotIn("cryptography", command[2], "the text is never part of the script")
        self.assertEqual(command[3], 'No "cryptography" end run')
        stderr.write.assert_not_called()
        with (
            mock.patch.object(start_up.sys, "platform", "darwin"),
            mock.patch.object(start_up.subprocess, "run", side_effect=OSError("no osascript")),
            mock.patch.object(start_up.sys, "stderr") as stderr,
        ):
            start_up.show_plain_error("No cryptography")
        stderr.write.assert_called()

    def test_without_a_message_box_windows_falls_back_to_stderr(self) -> None:
        user32 = mock.Mock()
        user32.MessageBoxW.side_effect = OSError("no desktop")
        with (
            mock.patch.object(start_up.sys, "platform", "win32"),
            mock.patch.object(start_up.ctypes, "windll", mock.Mock(user32=user32), create=True),
            mock.patch.object(start_up.sys, "stderr") as stderr,
        ):
            start_up.show_plain_error("No cryptography")
        stderr.write.assert_called()

    def test_with_everything_installed_the_qt_ui_runs(self) -> None:
        with mock.patch("numbergoup.ui_qt.main.run", return_value=0) as run:
            self.assertEqual(start_up.run_qt(Path(self._dir.name)), 0)
        run.assert_called_once_with(Path(self._dir.name))

    def test_nothing_missing_here(self) -> None:
        needed = start_up.PACKAGES | start_up.LIBRARIES
        self.assertEqual(start_up.missing_packages(needed), [])

    def test_unreadable_data_is_reported_not_raised(self) -> None:
        try:
            from numbergoup.ui_qt import main as qt_main
        except ImportError:
            self.skipTest("PySide6 isn't installed")
        with (
            mock.patch.object(qt_main, "ProfileStore", side_effect=OSError("disk on fire")),
            mock.patch.object(qt_main.QMessageBox, "critical") as shown,
        ):
            self.assertEqual(qt_main.run(Path(self._dir.name)), 1)
        self.assertIn("disk on fire", shown.call_args.args[2])


if __name__ == "__main__":
    unittest.main()
