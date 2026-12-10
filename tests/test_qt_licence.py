"""Tests for the full version on the desktop (Qt), offscreen: locked panels, the key window."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from checks import TEST_PRIVATE, TEST_PUBLIC, present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton, QScrollBar, QVBoxLayout, QWidget
    from qt_fakes import qt_app

    from numbergoup.ui_qt.licence.dialog import LicenceDialog
    from numbergoup.ui_qt.licence.view_only import ViewOnly
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost
from sealbox.licence import Licence, make_key, new_signing_key

from numbergoup import licensing
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import PanelKind
from numbergoup.storage.database import Database

CHEAP = ScryptCost(n=2**10)
THURSDAY = date(2026, 12, 10)
FULL_VERSION = {PanelKind.CALENDAR, PanelKind.BUDGET, PanelKind.QUEST_BOARD, PanelKind.QUESTS}


def key(private: bytes = TEST_PRIVATE) -> str:
    return make_key(private, Licence(licensing.FULL, 3, THURSDAY), licensing.STYLE)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ViewOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        qt_app()

    def test_clicks_are_held_back_but_scroll_bars_still_work(self) -> None:
        panel = QWidget()
        self.addCleanup(panel.close)
        box = QVBoxLayout(panel)
        button = QPushButton("Add")
        bar = QScrollBar(Qt.Orientation.Vertical)
        bar.setRange(0, 100)
        bar.setPageStep(10)
        bar.setFixedHeight(200)
        box.addWidget(button)
        box.addWidget(bar)
        panel.show()
        clicks: list[bool] = []
        button.clicked.connect(lambda: clicks.append(True))
        view_only = ViewOnly()
        self.addCleanup(view_only.deleteLater)
        view_only.set_locked(panel, True)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=bar.rect().bottomLeft() + _up(4))
        self.assertEqual(clicks, [])
        self.assertGreater(bar.value(), 0, "a scroll bar still scrolls")
        view_only.set_locked(panel, False)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(len(clicks), 1)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class FullVersionWindowTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        patcher = mock.patch.object(licensing, "public_key", return_value=TEST_PUBLIC)
        patcher.start()
        self.addCleanup(patcher.stop)
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database, clock=lambda: THURSDAY)
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)

    def locked_kinds(self) -> set[PanelKind]:
        panels = present(self.window.panels)
        return {s.kind for s in panels.grid.slots.values() if panels.locks.is_locked(s)}

    def notices(self) -> set[PanelKind]:
        panels = present(self.window.panels)
        return {s.kind for s in panels.grid.slots.values() if not s.notice.isHidden()}

    def test_a_new_profile_has_the_full_versions_panels_view_only(self) -> None:
        self.assertEqual(self.locked_kinds(), FULL_VERSION)
        self.assertEqual(self.notices(), FULL_VERSION)

    def test_a_click_in_a_locked_panel_is_held_back(self) -> None:
        panel = present(self.window.panels).quest_board
        button = next(b for b in panel.findChildren(QPushButton) if b.isVisible())
        clicks: list[bool] = []
        button.clicked.connect(lambda: clicks.append(True))
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(clicks, [])

    def test_the_key_window_refuses_a_bad_key_then_unlocks_and_removes(self) -> None:
        forger, _ = new_signing_key()
        dialog = LicenceDialog(self.window)
        self.addCleanup(dialog.close)
        dialog.key_field.setPlainText(key(forger))
        dialog.unlock()
        self.assertIn("isn't genuine", dialog.message.text())
        self.assertEqual(self.locked_kinds(), FULL_VERSION)

        dialog.key_field.setPlainText(key())
        dialog.unlock()
        self.assertEqual(self.locked_kinds(), set())
        self.assertEqual(self.notices(), set())
        self.assertIn("key no. 3", dialog.summary.text())
        self.assertTrue(dialog.key_field.isHidden())
        self.assertFalse(dialog.remove_button.isHidden())

        dialog.remove()
        self.assertEqual(self.locked_kinds(), FULL_VERSION)
        self.assertFalse(dialog.key_field.isHidden())

    def test_a_key_from_the_phone_unlocks_the_window(self) -> None:
        phone = Book(Database(Path(self._dir.name) / "phone.db"))
        self.addCleanup(phone.close)
        phone.licence.enter(key())
        self.book.merge(phone.changes_since())
        self.app.processEvents()
        self.assertEqual(self.locked_kinds(), set())

    def test_the_settings_menu_and_a_notice_open_the_key_window(self) -> None:
        bar = present(self.window.title_bar)
        with mock.patch.object(LicenceDialog, "exec", return_value=0) as shown:
            bar.settings.licence_action.trigger()
            slot = present(self.window.panels).grid.slots[PanelKind.BUDGET.key]
            slot.notice.click()
        self.assertEqual(shown.call_count, 2)


def _up(pixels: int) -> QPoint:
    return QPoint(4, -pixels)


if __name__ == "__main__":
    unittest.main()
