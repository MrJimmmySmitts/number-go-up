"""Tests for the journal's bullets on the desktop: one outline, saved bullet by bullet."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QMimeData, QPoint, Qt
    from PySide6.QtGui import QContextMenuEvent, QTextCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import choosing, qt_app

    from numbergoup.ui_qt.editors import outline_editor
    from numbergoup.ui_qt.editors.journal_outline import JournalOutline
    from numbergoup.ui_qt.editors.outline_editor import OUTLINE_MIME
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.domain.constants import MAX_BULLET_LENGTH
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
CTRL = Qt.KeyboardModifier.ControlModifier if QApplication is not None else None
ASK = "numbergoup.ui_qt.widgets.date_picker.DatePicker.ask"
DAY = [(0, "Walked the dogs"), (1, "the long way"), (2, "past the river"), (0, "Read")]


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class JournalOutlineTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", "correct horse")
        self.profile_id = self.store.profiles()[0].id
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.addCleanup(self.window.close)
        self.window.resize(1440, 900)
        self.window.show()
        self.window.activateWindow()
        self.journal = present(self.window.panels).journal
        self.editor: JournalOutline = self.journal.editor
        self.today = self.book.today()
        self.settle()

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def write(self, outline: list[tuple[int, str]], day: date | None = None) -> None:
        """Save bullets as the journal would, then show the day."""
        previous = None
        for level, text in outline:
            previous = self.book.journal.add(day or self.today, text, previous, level).id
        self.journal.show_entries()
        self.editor.setFocus()

    def saved(self, day: date | None = None) -> list[tuple[int, str]]:
        entries = self.book.journal.entries_on(day or self.today)
        return [(entry.level, entry.text) for entry in entries]

    def key(self, key: Qt.Key, modifiers: Qt.KeyboardModifier | None = None) -> None:
        QTest.keyClick(self.editor, key, modifiers or Qt.KeyboardModifier.NoModifier)
        self.settle(0.01)

    def put_cursor(self, bullet: int, offset: int = 0) -> None:
        cursor = self.editor.textCursor()
        cursor.setPosition(self.editor.document().findBlockByNumber(bullet).position() + offset)
        self.editor.setTextCursor(cursor)

    def point_in(self, bullet: int, offset: int) -> QPoint:
        cursor = QTextCursor(self.editor.document().findBlockByNumber(bullet))
        cursor.setPosition(cursor.position() + offset)
        return self.editor.cursorRect(cursor).center()

    def menu_on(self, bullet: int, label: str) -> None:
        point = self.point_in(bullet, 1)
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, point)
        with choosing(outline_editor, label):
            self.editor.contextMenuEvent(event)
        self.settle()

    def copied(self) -> tuple[str, Any]:
        data = QApplication.clipboard().mimeData()
        exact = json.loads(bytes(data.data(OUTLINE_MIME).data()).decode() or "null")
        return data.text(), exact

    # ----- selecting and copying across bullets -----

    def test_the_hint_starts_where_a_bullets_text_does(self) -> None:
        self.editor.set_outline(())
        self.assertIn("Start writing", self.editor.placeholderText())
        hint = self.editor.hint_rect()
        assert hint is not None
        self.assertEqual(hint.left(), self.editor.cursorRect().left())

    def test_ctrl_a_copies_the_whole_day(self) -> None:
        self.write(DAY)
        self.key(Qt.Key.Key_A, CTRL)
        self.key(Qt.Key.Key_C, CTRL)
        self.assertEqual(
            self.copied(),
            (
                "- Walked the dogs\n  - the long way\n    - past the river\n- Read",
                [list(pair) for pair in DAY],
            ),
        )

    def test_a_drag_across_bullets_selects_and_copies_them(self) -> None:
        self.write(DAY)
        viewport = self.editor.viewport()
        start, end = self.point_in(0, 7), self.point_in(1, 3)
        left, plain = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        QTest.mousePress(viewport, left, plain, start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, left, plain, end)
        self.key(Qt.Key.Key_C, CTRL)
        self.assertEqual(self.copied()[1], [[0, "the dogs"], [1, "the"]])

    def test_whats_highlighted_is_exactly_whats_copied(self) -> None:
        """Selecting in one bullet, then another, leaves only the second highlighted."""
        self.write(DAY)
        self.put_cursor(0)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        self.put_cursor(3)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        cursor = self.editor.textCursor()
        self.assertEqual(cursor.selectedText(), "Read", "the one selection there is")
        self.key(Qt.Key.Key_C, CTRL)
        self.assertEqual(self.copied(), ("Read", [[0, "Read"]]))

    def test_bullets_copied_from_a_note_paste_into_the_journal(self) -> None:
        self.write([(0, "Shopping")])
        data = QMimeData()
        data.setText("- milk\n  - oat")
        data.setData(OUTLINE_MIME, json.dumps([[0, "milk"], [1, "oat"]]).encode())
        self.put_cursor(0, len("Shopping"))
        self.key(Qt.Key.Key_Return)
        self.key(Qt.Key.Key_Tab)
        self.editor.insertFromMimeData(data)
        self.journal.flush()
        self.assertEqual(self.saved(), [(0, "Shopping"), (1, "milk"), (2, "oat")])

    # ----- saving -----

    def test_typing_saves_after_a_pause_and_tab_saves_a_level(self) -> None:
        self.editor.start_bullet_at_end()
        QTest.keyClicks(self.editor, "Walked the dogs")
        self.assertEqual(self.saved(), [], "not saved while still typing")
        self.settle(0.9)  # the save waits 0.7s after the last key
        self.assertEqual(self.saved(), [(0, "Walked the dogs")])
        self.key(Qt.Key.Key_Return)
        QTest.keyClicks(self.editor, "the long way")
        self.key(Qt.Key.Key_Tab)
        self.settle(0.9)
        self.assertEqual(self.saved(), [(0, "Walked the dogs"), (1, "the long way")])

    def test_only_top_bullets_count_towards_the_tier(self) -> None:
        self.write(DAY)
        self.assertEqual(self.book.journal.state(self.today).bullets, 2)
        self.assertEqual(self.journal._count.text(), "2 bullets + 2 under")
        self.put_cursor(3)
        self.key(Qt.Key.Key_Tab)  # Read goes under the walk: one top bullet left
        self.journal.flush()
        self.assertEqual(self.book.journal.state(self.today).bullets, 1)
        self.assertEqual(self.journal._count.text(), "1 bullet + 3 under")

    def test_saving_keeps_each_bullet_that_stays(self) -> None:
        """An edit changes only the bullets it touched: the others keep their entries."""
        self.write(DAY)
        before = {entry.text: entry.id for entry in self.book.journal.entries_on(self.today)}
        self.put_cursor(1, len("the long way"))
        QTest.keyClicks(self.editor, " home")
        self.put_cursor(3)
        self.key(Qt.Key.Key_Return)  # a new bullet before Read
        self.put_cursor(3)
        QTest.keyClicks(self.editor, "Supper")
        self.journal.flush()
        after = self.book.journal.entries_on(self.today)
        self.assertEqual(
            [(entry.level, entry.text) for entry in after],
            [*DAY[:1], (1, "the long way home"), DAY[2], (0, "Supper"), DAY[3]],
        )
        ids = [entry.id for entry in after]
        self.assertEqual(
            [ids[0], ids[1], ids[2], ids[4]],
            [before["Walked the dogs"], before["the long way"], before["past the river"],
             before["Read"]],
        )  # fmt: skip
        self.assertNotIn(ids[3], before.values(), "Supper is new")

    def test_enter_splits_backspace_joins_and_undo_comes_back(self) -> None:
        self.write([(0, "Coffeewalk")])
        self.put_cursor(0, len("Coffee"))
        self.key(Qt.Key.Key_Return)
        self.journal.flush()
        self.assertEqual(self.saved(), [(0, "Coffee"), (0, "walk")])
        self.key(Qt.Key.Key_Backspace)
        self.journal.flush()
        self.assertEqual(self.saved(), [(0, "Coffeewalk")])
        self.key(Qt.Key.Key_Z, CTRL)
        self.key(Qt.Key.Key_Z, CTRL)
        self.journal.flush()
        self.assertEqual(self.saved(), [(0, "Coffeewalk")], "back as it was, once")

    def test_a_bullet_emptied_or_never_written_isnt_kept(self) -> None:
        self.write([(0, "one"), (0, "two")])
        self.put_cursor(1)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_Delete)
        self.editor.start_bullet_at_end()
        self.journal.flush()
        self.assertEqual(self.saved(), [(0, "one")])

    def test_closing_saves_what_was_typed(self) -> None:
        self.editor.start_bullet_at_end()
        QTest.keyClicks(self.editor, "Last thought")
        self.key(Qt.Key.Key_Tab)  # the first bullet stays at the top
        self.window.close()
        book = Book(self.store.unlock(self.profile_id, "correct horse"))
        self.addCleanup(book.close)
        entries = book.journal.entries_on(self.today)
        self.assertEqual([(e.level, e.text) for e in entries], [(0, "Last thought")])

    def test_a_bullet_too_long_to_save_leaves_the_rest_saved(self) -> None:
        self.write([(0, "short")])
        self.editor.start_bullet_at_end()
        self.editor.insertPlainText("x" * (MAX_BULLET_LENGTH + 1))
        self.journal.flush()
        self.assertEqual(self.saved(), [(0, "short")])
        self.menu_on(0, "Add to the task catalogue")  # which bullet is which is still known
        self.assertTrue(self.book.tasks.find("short"))

    # ----- the bullet menu -----

    def test_moving_a_bullet_takes_the_bullets_under_it(self) -> None:
        self.write(DAY)
        yesterday = self.today - timedelta(days=1)
        self.write([(0, "Slept in")], yesterday)
        self.journal.show_entries()
        with mock.patch(ASK, return_value=None):
            self.menu_on(1, "Move to another day")
        self.assertEqual(self.saved(), DAY, "no day picked: they stay")
        with mock.patch(ASK, return_value=yesterday):
            self.menu_on(1, "Move to another day")
        self.assertEqual(self.saved(), [DAY[0], DAY[3]])
        self.assertEqual(
            self.saved(yesterday), [(0, "Slept in"), (0, "the long way"), (1, "past the river")]
        )
        self.assertEqual(self.editor.outline(), [DAY[0], DAY[3]], "shown as they are now")

    def test_deleting_a_bullet_takes_the_bullets_under_it(self) -> None:
        self.write(DAY)
        self.menu_on(0, "Delete bullet")
        self.assertEqual(self.saved(), [DAY[3]])
        self.assertEqual(self.editor.outline(), [DAY[3]])

    def test_a_bullet_goes_to_the_task_catalogue(self) -> None:
        self.write(DAY)
        self.menu_on(2, "Add to the task catalogue")
        self.assertTrue(self.book.tasks.find("past the river"))

    def test_an_unsaved_bullet_can_only_be_deleted(self) -> None:
        self.write([(0, "one")])
        self.editor.start_bullet_at_end()
        point = self.point_in(1, 0)
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, point)
        with self.assertRaises(StopIteration), choosing(outline_editor, "Move to another"):
            self.editor.contextMenuEvent(event)
        self.menu_on(1, "Delete bullet")
        self.assertEqual(self.editor.outline(), [(0, "one")])

    def test_a_new_day_shows_its_own_bullets(self) -> None:
        yesterday = self.today - timedelta(days=1)
        self.write([(0, "Slept in"), (1, "till ten")], yesterday)
        self.write([(0, "Up early")])
        self.journal.go(-1)
        self.assertEqual(self.editor.outline(), [(0, "Slept in"), (1, "till ten")])
        self.journal.go_today()
        self.assertEqual(self.editor.outline(), [(0, "Up early")])


if __name__ == "__main__":
    unittest.main()
