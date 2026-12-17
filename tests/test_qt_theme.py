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

from numbergoup.palette import (
    BACKGROUND_SETTING,
    HIGHLIGHT_SETTING,
    Background,
    Highlight,
    choices_of,
)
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

    def test_a_new_profile_starts_on_midnight_and_gold(self) -> None:
        self.assertEqual(choices_of(self.window.colours), (Background.MIDNIGHT, Highlight.GOLD))

    def test_picking_a_background_shows_it_at_once_and_keeps_the_highlight(self) -> None:
        dialog = self.dialog()
        dialog.highlights[Highlight.EMBER].click()
        dialog.backgrounds[Background.SEA].click()
        self.assertEqual(choices_of(self.window.colours), (Background.SEA, Highlight.EMBER))
        self.assertEqual(self.book.setting(BACKGROUND_SETTING, ""), "sea")
        self.assertTrue(dialog.backgrounds[Background.SEA].isChecked())
        self.assertEqual(sum(s.isChecked() for s in dialog.backgrounds.values()), 1)

    def test_picking_a_highlight_keeps_the_background(self) -> None:
        dialog = self.dialog()
        dialog.backgrounds[Background.VIOLET].click()
        dialog.highlights[Highlight.ARCANE].click()
        self.assertEqual(choices_of(self.window.colours), (Background.VIOLET, Highlight.ARCANE))
        self.assertEqual(self.book.setting(HIGHLIGHT_SETTING, ""), "arcane")
        self.assertTrue(dialog.highlights[Highlight.ARCANE].isChecked())
        self.assertEqual(sum(s.isChecked() for s in dialog.highlights.values()), 1)

    def test_each_swatch_shows_the_theme_it_would_give(self) -> None:
        dialog = self.dialog()
        swatch = dialog.highlights[Highlight.MOONLIGHT]
        self.assertEqual(choices_of(swatch.shows), (Background.MIDNIGHT, Highlight.MOONLIGHT))
        self.assertFalse(swatch.grab().isNull())

    def test_the_theme_is_kept_when_the_profile_opens_again(self) -> None:
        self.window.set_theme(Background.OBSIDIAN, Highlight.EMERALD)
        self.window.close()
        self.app.processEvents()
        again = self.open(Book(self.store.unlock(self.profile_id, PASSWORD)))
        self.assertEqual(choices_of(again.colours), (Background.OBSIDIAN, Highlight.EMERALD))

    def test_damaged_stored_choices_show_the_default(self) -> None:
        self.book.set_setting(BACKGROUND_SETTING, "lava")
        self.book.set_setting(HIGHLIGHT_SETTING, ["gold"])
        self.assertEqual(choices_of(self.window.colours), (Background.MIDNIGHT, Highlight.GOLD))

    def test_every_town_square_panel_has_a_banner_with_its_title(self) -> None:
        from PySide6.QtWidgets import QFrame, QLabel

        from numbergoup.ui_qt.square.slot import PanelSlot

        slots = self.window.findChildren(PanelSlot)
        self.assertTrue(slots)
        for slot in slots:
            banners = slot.panel.findChildren(QFrame, "banner")  # (the fold bar is another)
            self.assertEqual(len(banners), 1, slot.objectName())
            self.assertTrue(banners[0].findChildren(QLabel, "heading"), slot.objectName())

    def test_settings_opens_the_theme_window(self) -> None:
        settings = self.window.title_bar.settings
        self.assertIn("Theme", settings.theme_window_action.text())


if __name__ == "__main__":
    unittest.main()
