"""Tests for the Qt main window so far (header, character strip), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QLineEdit, QPushButton
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.domain.errors import UserError
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtMainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.profile_id = self.store.profiles()[0].id
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.show()
        self.app.processEvents()

    def tearDown(self) -> None:
        if self.window.isVisible():
            self.window.close()
        self._dir.cleanup()

    def labels(self) -> list[str]:
        return [w.text() for w in self.window.findChildren(QLabel) if w.isVisible()]

    def button(self, prefix: str) -> QPushButton:
        return next(
            b
            for b in self.window.findChildren(QPushButton)
            if b.isVisible() and b.text().strip().endswith(prefix)
        )

    def test_logging_a_task_updates_the_strip_and_summary(self) -> None:
        self.assertTrue(any(t.endswith("Nothing done yet today") for t in self.labels()))
        self.assertIn("The Tavern", self.labels())
        task = self.book.tasks.find("Organise a community event")[0].task
        self.book.tasks.log(task.id)
        self.app.processEvents()
        labels = self.labels()
        self.assertTrue(any("1 done today" in t for t in labels), labels)
        self.assertTrue(any("XP earned" in t and t.startswith("Level 2") for t in labels), labels)
        self.assertIn("▲ 1-day streak", labels)

    def settings(self) -> Any:
        return self.window.title_bar.settings

    def test_theme_toggle_rebuilds_and_is_remembered(self) -> None:
        self.assertIn("Dark mode", self.settings().theme_action.text())
        self.settings().theme_action.trigger()
        self.app.processEvents()
        self.assertEqual(self.book.setting("theme", None), "dark")
        self.assertIn("Light mode", self.settings().theme_action.text())
        self.assertIsNotNone(self.window.strip)

    def test_volume_slider_and_sound_toggle(self) -> None:
        settings = self.settings()
        settings.volume.setValue(52)
        self.assertEqual(self.book.setting("sound.volume", None), 50, "snapped to steps of 5")
        self.assertIn("Sound on", settings.sound_action.text())
        settings.sound_action.trigger()
        self.assertFalse(self.book.setting("sound", None))
        self.assertIn("Sound off", settings.sound_action.text())
        settings.volume.setValue(0)
        settings.sound_action.trigger()
        self.assertTrue(self.book.setting("sound", None))
        self.assertEqual(self.book.setting("sound.volume", None), 50, "unmuting at 0 picks 50%")

    def test_the_title_bar_has_the_main_buttons(self) -> None:
        for text in ("Records", "Unlock Mode", "Settings  ▾", "Mini view"):
            self.assertIsNotNone(self.button(text), text)
        self.assertIn("The Tavern", self.window.windowTitle())

    def test_call_reports_problems_in_the_status_line(self) -> None:
        def fails() -> None:
            raise UserError("That can't be done.")

        self.assertIsNone(self.window.call(fails))
        self.assertIn("That can't be done.", self.labels())
        self.assertTrue(self.window.call(lambda: None))

    def test_renaming_the_character(self) -> None:
        with mock.patch(
            "numbergoup.ui_qt.character.QInputDialog.getText", return_value=("  Allo   Bear ", True)
        ):
            self.window.strip.rename()
        self.assertEqual(self.book.setting("character.name", None), "Allo Bear")
        self.assertIn("Allo Bear", self.labels())

    def test_closing_releases_the_profile(self) -> None:
        self.window.close()
        database = self.store.unlock(self.profile_id, "correct horse")  # not locked any more
        Book(database).close()


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtSessionTests(unittest.TestCase):
    def test_login_then_main_window(self) -> None:
        from numbergoup.ui_qt.main import QtSession

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            session = QtSession(ProfileStore(Path(folder), cost=CHEAP), legacy=[])
            login = session.login
            for field, text in zip(
                [w for w in login.findChildren(QLineEdit) if w.isVisible()],
                ("Jim", "correct horse", "correct horse"),
                strict=True,
            ):
                field.setText(text)
            create = next(
                b for b in login.findChildren(QPushButton) if b.text() == "Create profile"
            )
            create.click()
            for _ in range(300):  # creating a profile runs on a short timer
                app.processEvents()
                time.sleep(0.01)
                if not login._busy and any(b.isVisible() for b in login.findChildren(QCheckBox)):
                    break
            next(b for b in login.findChildren(QCheckBox) if b.isVisible()).setChecked(True)
            next(
                b
                for b in login.findChildren(QPushButton)
                if b.isVisible() and b.text() == "Continue"
            ).click()
            app.processEvents()
            self.assertIsNotNone(session.window)
            self.assertTrue(session.window.isVisible())
            self.assertFalse(login.isVisible())
            session.window.close()


if __name__ == "__main__":
    unittest.main()
