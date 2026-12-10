"""The Theme window and theme switching in the Qt main window, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app

    from numbergoup.ui_qt.windows.theme_dialog import ThemeDialog
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.palette import BASE_SETTING, THEME_SETTING, Base, base_of, is_light
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ThemeWindowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", PASSWORD)
        self.profile_id = self.store.profiles()[0].id
        self.book = Book(database)
        self.window = self.open(self.book)

    def open(self, book: Book):  # type: ignore[no-untyped-def]
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(book)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: window.close() if window.isVisible() else None)
        return window

    def dialog(self) -> ThemeDialog:
        dialog = ThemeDialog(self.window)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_a_new_profile_starts_on_midnight(self) -> None:
        self.assertIs(base_of(self.window.colours), Base.MIDNIGHT)

    def test_picking_a_base_shows_it_at_once_and_keeps_the_light(self) -> None:
        dialog = self.dialog()
        night = not is_light(self.window.colours)
        dialog.swatches[Base.FOREST].click()
        self.assertIs(base_of(self.window.colours), Base.FOREST)
        self.assertEqual(not is_light(self.window.colours), night)
        self.assertEqual(self.book.setting(BASE_SETTING, ""), "forest")
        self.assertTrue(dialog.swatches[Base.FOREST].isChecked())
        self.assertEqual(sum(s.isChecked() for s in dialog.swatches.values()), 1)

    def test_night_and_day_keep_the_base(self) -> None:
        dialog = self.dialog()
        dialog.swatches[Base.WINE].click()
        dialog.day.click()
        self.assertTrue(is_light(self.window.colours))
        self.assertEqual(self.book.setting(THEME_SETTING, ""), "light")
        dialog.night.click()
        self.assertFalse(is_light(self.window.colours))
        self.assertIs(base_of(self.window.colours), Base.WINE)
        self.assertEqual(dialog.chosen, (Base.WINE, True))

    def test_the_quick_switch_keeps_the_base_too(self) -> None:
        self.window.set_theme(Base.OAK, dark=False)
        self.window.toggle_theme()
        self.assertFalse(is_light(self.window.colours))
        self.assertIs(base_of(self.window.colours), Base.OAK)

    def test_the_theme_is_kept_when_the_profile_opens_again(self) -> None:
        self.window.set_theme(Base.SLATE, dark=True)
        self.window.close()
        self.app.processEvents()
        again = self.open(Book(self.store.unlock(self.profile_id, PASSWORD)))
        self.assertIs(base_of(again.colours), Base.SLATE)
        self.assertFalse(is_light(again.colours))

    def test_a_damaged_stored_base_shows_the_default(self) -> None:
        self.book.set_setting(BASE_SETTING, "lava")
        self.assertIs(base_of(self.window.colours), Base.MIDNIGHT)

    def test_settings_opens_the_theme_window(self) -> None:
        settings = self.window.title_bar.settings
        self.assertIn("Theme", settings.theme_window_action.text())


if __name__ == "__main__":
    unittest.main()
