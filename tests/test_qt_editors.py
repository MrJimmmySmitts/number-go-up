"""Tests for the Qt journal and notes panels, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMessageBox
    from qt_fakes import choosing, qt_app

except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.domain.notes import NoteColour
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtEditorTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.profile_id = self.store.profiles()[0].id
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.window.activateWindow()
        self.settle()
        self.journal = present(self.window.panels).journal
        self.notes = present(self.window.panels).notes
        self.today = self.book.today()

    def tearDown(self) -> None:
        if self.window.isVisible():
            self.window.close()
        self._dir.cleanup()

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def saved(self, day: date | None = None) -> list[str]:
        return [e.text for e in self.book.journal.entries_on(day or self.today)]

    # ----- journal (its bullets are tests/test_qt_journal_outline.py) -----

    def test_the_calendar_picks_the_day(self) -> None:
        yesterday = self.today - timedelta(days=1)
        ask = "numbergoup.ui_qt.widgets.date_picker.DatePicker.ask"
        with mock.patch(ask, return_value=None):
            self.journal._pick_day()
        self.assertEqual(self.journal.day, self.today)
        with mock.patch(ask, return_value=yesterday):
            self.journal._pick_day()
        self.assertEqual(self.journal.day, yesterday)
        self.assertTrue(self.journal._today.isEnabled())
        self.journal.go_today()
        self.assertEqual(self.journal.day, self.today)

    def test_the_top_tier_says_so(self) -> None:
        for number in range(40):
            self.book.journal.add(self.today, f"bullet {number}")
            if self.book.journal.state(self.today).next_tier is None:
                break
        self.journal.show_entries()
        self.assertEqual(self.journal._next_tier.text(), "Top tier!")

    def test_reaching_a_tier_is_announced(self) -> None:
        for text in ("a", "b", "c"):
            self.book.journal.add(self.today, text)
        self.settle()
        self.assertIn("Journal reached", present(self.window._status).text())

    # ----- notes -----

    def test_writing_and_saving_a_note(self) -> None:
        notes = self.notes
        self.assertEqual(notes.saved_cards(), [])
        QTest.keyClicks(notes._title, "Shopping")
        self.assertTrue(notes.dirty)
        notes.editor.start_bullet_at_end()
        QTest.keyClicks(notes.editor, "Oat milk")
        notes.save()
        self.assertFalse(notes.dirty)
        self.assertEqual([n.title for n in self.book.notes.all()], ["Shopping"])
        self.assertEqual(self.book.notes.all()[0].bullets, ("Oat milk",))
        self.assertEqual([c.note.title for c in notes.saved_cards()], ["Shopping"])
        self.assertIn("Note saved", present(self.window._status).text())

    def test_new_note_keeps_the_old_one_and_open_switches(self) -> None:
        notes = self.notes
        QTest.keyClicks(notes._title, "Ideas")
        notes.new_note()
        self.assertEqual([n.title for n in self.book.notes.all()], ["Ideas"], "saved quietly")
        self.assertEqual(notes.title_text(), "")
        notes.open_note(self.book.notes.all()[0])
        self.assertEqual(notes.title_text(), "Ideas")

    def test_saved_note_cards_and_their_menu(self) -> None:
        from numbergoup.ui_qt.editors import notes_panel

        self.book.notes.save(None, "Shopping", ["milk"], NoteColour.BLUE)
        self.book.notes.save(None, "Ideas", ["kayak"], NoteColour.BLUE)
        self.settle()
        notes = self.notes
        card = next(c for c in notes.saved_cards() if c.note.title == "Shopping")
        QTest.mouseClick(card, Qt.MouseButton.RightButton)
        self.assertEqual(notes.title_text(), "", "only a left click opens")
        QTest.mouseClick(card, Qt.MouseButton.LeftButton)
        self.assertEqual(notes.title_text(), "Shopping")
        card = next(c for c in notes.saved_cards() if c.note.title == "Ideas")
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(1, 1), QPoint(1, 1))
        with choosing(notes_panel, "Open"):
            card.contextMenuEvent(event)
        self.assertEqual(notes.title_text(), "Ideas")
        with (
            choosing(notes_panel, "Delete note"),
            mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No),
        ):
            card.contextMenuEvent(event)
        self.assertEqual(len(self.book.notes.all()), 2, "kept when the answer is no")

    def test_bullets_in_a_note(self) -> None:
        notes = self.notes
        QTest.keyClicks(notes._title, "Packing")
        notes.editor.start_bullet_at_end()
        QTest.keyClicks(notes.editor, "Tent")
        QTest.keyClick(notes.editor, Qt.Key.Key_Return)
        notes.editor.start_bullet_at_end()
        self.assertEqual(notes.editor.outline(), [(0, "Tent"), (0, "")], "the empty one is reused")
        notes.save()
        self.assertEqual(self.book.notes.all()[0].bullets, ("Tent",), "an empty bullet is dropped")

    def test_an_empty_note_isnt_saved_and_a_bad_colour_is_forgotten(self) -> None:
        from numbergoup.ui_qt.editors.notes_panel import NotesPanel

        notes = self.notes
        notes.mark_dirty()
        notes.save_if_needed()
        self.assertEqual(self.book.notes.all(), [])
        self.book.set_setting("notes.colour", "plaid")
        panel = NotesPanel(self.window)
        self.addCleanup(panel.deleteLater)
        self.assertIs(panel._colour, NoteColour.BLUE)

    def test_colour_and_delete(self) -> None:
        self.book.notes.save(None, "Old", ["x"], NoteColour.BLUE)
        self.settle()
        notes = self.notes
        notes.open_note(self.book.notes.all()[0])
        notes._cycle_colour()
        self.assertTrue(notes.dirty)
        self.assertEqual(self.book.setting("notes.colour", None), NoteColour.BLUE.next().value)
        note = self.book.notes.all()[0]
        with mock.patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
        ):
            notes.delete_note(note)
        self.assertEqual(self.book.notes.all(), [])
        self.assertEqual(notes.title_text(), "")


if __name__ == "__main__":
    unittest.main()
