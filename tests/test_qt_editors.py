"""Tests for the Qt journal and notes panels and their bullet editor, run offscreen."""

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

    from numbergoup.ui_qt.editors.bullet_editor import BulletRow
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.domain.notes import NoteColour
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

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

    def type_into(self, row: BulletRow, text: str) -> None:
        row.focus()
        QTest.keyClicks(row.text, text)

    # ----- journal -----

    def test_typing_a_bullet_saves_it_after_a_pause(self) -> None:
        self.journal.editor.add_at_end()
        row = self.journal.editor.rows[-1]
        self.type_into(row, "Walked the dogs")
        self.assertEqual(self.saved(), [], "not saved while still typing")
        self.settle(0.9)  # the save waits 0.7s after the last key
        self.assertEqual(self.saved(), ["Walked the dogs"])
        self.assertIn("1 bullet", self.journal._count.text())

    def test_enter_splits_and_backspace_joins(self) -> None:
        editor = self.journal.editor
        editor.add_at_end()
        first = editor.rows[-1]
        self.type_into(first, "Coffeewalk")
        cursor = first.text.textCursor()
        cursor.setPosition(6)
        first.text.setTextCursor(cursor)
        QTest.keyClick(first.text, Qt.Key.Key_Return)
        self.assertEqual(editor.values(), ["Coffee", "walk"])
        self.assertEqual(self.saved(), ["Coffee", "walk"], "both halves saved straight away")
        second = editor.rows[1]
        self.assertTrue(second.text.hasFocus())
        QTest.keyClick(second.text, Qt.Key.Key_Backspace)
        self.assertEqual(editor.values(), ["Coffee walk"])
        self.journal.flush()
        self.assertEqual(self.saved(), ["Coffee walk"])

    def test_arrows_move_between_bullets(self) -> None:
        for text in ("one", "two"):
            self.book.journal.add(
                self.today,
                text,
                None if text == "one" else self.book.journal.entries_on(self.today)[0].id,
            )
        self.journal.show_entries()
        top, bottom = self.journal.editor.rows
        top.focus()
        QTest.keyClick(top.text, Qt.Key.Key_Down)
        self.assertTrue(bottom.text.hasFocus())
        QTest.keyClick(bottom.text, Qt.Key.Key_Up)
        self.assertTrue(top.text.hasFocus())

    def test_leaving_an_empty_bullet_removes_it(self) -> None:
        editor = self.journal.editor
        editor.add_at_end()
        self.assertEqual(len(editor.rows), 1)
        self.journal.flush()
        self.assertEqual(editor.rows, [])
        self.assertEqual(self.saved(), [])

    def test_days_and_bullet_menu_actions(self) -> None:
        self.book.journal.add(self.today, "Buy birdseed")
        self.journal.show_entries()
        row = self.journal.editor.rows[0]
        self.journal.copy_to_tasks(present(row.entry_id))
        self.assertTrue(self.book.tasks.find("Buy birdseed"))
        yesterday = self.today - timedelta(days=1)
        self.journal.move_to(row, yesterday)
        self.assertEqual(self.saved(), [])
        self.assertEqual(self.saved(yesterday), ["Buy birdseed"])
        self.journal.go(-1)
        self.assertEqual(self.journal.day, yesterday)
        self.assertEqual(self.journal.editor.values(), ["Buy birdseed"])
        self.assertTrue(self.journal._today.isEnabled())
        self.journal.delete(self.journal.editor.rows[0])
        self.assertEqual(self.saved(yesterday), [])
        self.journal.go_today()
        self.assertEqual(self.journal.day, self.today)

    def test_the_bullet_menu_and_the_calendar(self) -> None:
        from numbergoup.ui_qt.editors import journal_panel

        self.book.journal.add(self.today, "Buy birdseed")
        self.book.journal.add(self.today, "Clean the feeder")
        self.journal.show_entries()
        first = self.journal.editor.rows[0]
        with choosing(journal_panel, "Add to the task catalogue"):
            self.journal.editor.row_menu(QPoint(0, 0), first)
        self.assertTrue(self.book.tasks.find(first.value()))
        yesterday = self.today - timedelta(days=1)
        ask = "numbergoup.ui_qt.widgets.date_picker.DatePicker.ask"
        with choosing(journal_panel, "Move to another day"), mock.patch(ask, return_value=None):
            self.journal.editor.row_menu(QPoint(0, 0), first)
        self.assertEqual(len(self.saved()), 2, "no day picked: it stays")
        with (
            choosing(journal_panel, "Move to another day"),
            mock.patch(ask, return_value=yesterday),
        ):
            self.journal.editor.row_menu(QPoint(0, 0), first)
        self.assertEqual(len(self.saved(yesterday)), 1)
        with choosing(journal_panel, "Delete bullet"):
            self.journal.editor.row_menu(QPoint(0, 0), self.journal.editor.rows[0])
        self.assertEqual(self.saved(), [])
        self.journal.editor.add_at_end()
        unsaved = self.journal.editor.rows[-1]
        self.journal.move_to(unsaved, yesterday)  # never saved: nothing to move
        self.assertEqual(len(self.saved(yesterday)), 1)
        with mock.patch(ask, return_value=None):
            self.journal._pick_day()
        self.assertEqual(self.journal.day, self.today)
        with mock.patch(ask, return_value=yesterday):
            self.journal._pick_day()
        self.assertEqual(self.journal.day, yesterday)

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

    def test_closing_saves_unsaved_journal_typing(self) -> None:
        self.journal.editor.add_at_end()
        self.type_into(self.journal.editor.rows[-1], "Last thought")
        self.window.close()
        book = Book(self.store.unlock(self.profile_id, "correct horse"))
        self.assertEqual([e.text for e in book.journal.entries_on(self.today)], ["Last thought"])
        book.close()

    # ----- notes -----

    def test_writing_and_saving_a_note(self) -> None:
        notes = self.notes
        self.assertEqual(notes.saved_cards(), [])
        QTest.keyClicks(notes._title, "Shopping")
        self.assertTrue(notes.dirty)
        notes.editor.add_at_end()
        self.type_into(notes.editor.rows[-1], "Oat milk")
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
        from numbergoup.ui_qt.editors import notes_panel

        notes = self.notes
        QTest.keyClicks(notes._title, "Packing")
        notes.editor.add_at_end()
        self.type_into(notes.editor.rows[-1], "Tent")
        notes.editor.add_at_end()
        empty = notes.editor.rows[-1]
        notes.editor.commit(empty, finishing=True)
        self.assertEqual(notes.editor.values(), ["Tent"], "an empty bullet is dropped")
        notes.save()
        with choosing(notes_panel, "Delete bullet"):
            notes.editor.row_menu(QPoint(0, 0), notes.editor.rows[0])
        self.assertEqual(notes.editor.values(), [])
        self.assertTrue(notes.dirty)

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
