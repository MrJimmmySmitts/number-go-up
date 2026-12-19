"""Tests for a note's bullets on the desktop: selecting, copying, pasting, levels (offscreen)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QMimeData, QPoint, Qt
    from PySide6.QtGui import QContextMenuEvent, QTextCursor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QTextEdit
    from qt_fakes import choosing, qt_app

    from numbergoup.ui_qt.editors.outline_editor import OUTLINE_MIME, OutlineEditor
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.domain.notes import NoteColour
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
CTRL = Qt.KeyboardModifier.ControlModifier if QApplication is not None else None
TRIP = [(0, "Pack"), (1, "tent"), (2, "pegs"), (0, "Food")]


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class NoteOutlineTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.addCleanup(self.window.close)
        self.window.resize(1440, 900)
        self.window.show()
        self.window.activateWindow()
        self.notes = present(self.window.panels).notes
        self.editor: OutlineEditor = self.notes.editor
        self.settle()

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def open_trip(self) -> None:
        levels = [level for level, _ in TRIP]
        self.book.notes.save(None, "Trip", [t for _, t in TRIP], NoteColour.GREEN, levels)
        self.settle()
        self.notes.open_note(self.book.notes.all()[0])
        self.editor.setFocus()

    def key(self, key: Qt.Key, modifiers: Qt.KeyboardModifier | None = None) -> None:
        QTest.keyClick(self.editor, key, modifiers or Qt.KeyboardModifier.NoModifier)
        self.settle(0.01)

    def put_cursor(self, bullet: int, offset: int = 0) -> None:
        cursor = self.editor.textCursor()
        cursor.setPosition(self.editor.document().findBlockByNumber(bullet).position() + offset)
        self.editor.setTextCursor(cursor)

    def copied(self) -> tuple[str, Any]:
        data = QApplication.clipboard().mimeData()
        exact = json.loads(bytes(data.data(OUTLINE_MIME).data()).decode() or "null")
        return data.text(), exact

    def point_in(self, bullet: int, offset: int) -> QPoint:
        cursor = QTextCursor(self.editor.document().findBlockByNumber(bullet))
        cursor.setPosition(cursor.position() + offset)
        return self.editor.cursorRect(cursor).center()

    # ----- the hint -----

    def test_the_hint_starts_where_a_bullets_text_does(self) -> None:
        self.editor.set_outline(())
        self.assertIn("Jot it down", self.editor.placeholderText())
        hint = self.editor.hint_rect()
        assert hint is not None
        self.assertEqual(hint.left(), self.editor.cursorRect().left())
        self.editor.set_outline([(0, "Pack")])
        self.assertIsNone(self.editor.hint_rect())

    # ----- selecting and copying across bullets -----

    def test_ctrl_a_copies_every_bullet_with_its_level(self) -> None:
        self.open_trip()
        self.key(Qt.Key.Key_A, CTRL)
        self.key(Qt.Key.Key_C, CTRL)
        text, exact = self.copied()
        self.assertEqual(text, "- Pack\n  - tent\n    - pegs\n- Food")
        self.assertEqual(exact, [list(pair) for pair in TRIP])

    def test_a_drag_across_bullets_selects_and_copies_them(self) -> None:
        self.open_trip()
        viewport = self.editor.viewport()
        start, end = self.point_in(0, 1), self.point_in(2, 2)
        left, plain = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        QTest.mousePress(viewport, left, plain, start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, left, plain, end)
        self.key(Qt.Key.Key_C, CTRL)
        self.assertEqual(
            self.copied(),
            ("- ack\n  - tent\n    - pe", [[0, "ack"], [1, "tent"], [2, "pe"]]),
        )

    def test_shift_click_extends_the_selection_to_another_bullet(self) -> None:
        self.open_trip()
        self.put_cursor(1)
        QTest.mouseClick(
            self.editor.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.ShiftModifier,
            self.point_in(3, 4),
        )
        self.key(Qt.Key.Key_C, CTRL)
        self.assertEqual(self.copied()[1], [[1, "tent"], [2, "pegs"], [0, "Food"]])

    def test_whats_highlighted_is_exactly_whats_copied(self) -> None:
        """Selecting in one bullet, then another, leaves only the second highlighted."""
        self.open_trip()
        self.put_cursor(0)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        self.put_cursor(1)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_C, CTRL)
        holding = [
            box for box in self.notes.findChildren(QTextEdit) if box.textCursor().hasSelection()
        ]
        self.assertEqual(holding, [self.editor], "one selection in the whole note")
        self.assertEqual(self.editor.textCursor().selectedText(), "tent")
        self.assertEqual(self.copied(), ("tent", [[1, "tent"]]))

    def test_part_of_one_bullet_copies_as_just_its_text(self) -> None:
        self.open_trip()
        self.put_cursor(2, 1)
        self.key(Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_C, CTRL)
        self.assertEqual(self.copied()[0], "eg")

    # ----- pasting -----

    def test_copied_bullets_paste_back_as_bullets_under_the_cursor(self) -> None:
        self.open_trip()
        self.put_cursor(1)
        self.key(Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_C, CTRL)  # tent (1), pegs (2)
        self.notes.new_note()
        self.editor.set_outline([(0, "Camp"), (1, "")])
        self.put_cursor(1)
        self.editor.setFocus()
        self.key(Qt.Key.Key_V, CTRL)
        self.settle()
        self.assertEqual(self.editor.outline(), [(0, "Camp"), (1, "tent"), (2, "pegs")])
        self.assertTrue(self.notes.dirty)

    def test_a_list_from_another_app_pastes_as_bullets(self) -> None:
        data = QMimeData()
        data.setText("Shopping:\n  * milk\n      oat\n  * bread")
        self.editor.setFocus()
        self.editor.insertFromMimeData(data)
        self.settle()
        self.assertEqual(
            self.editor.outline(), [(0, "Shopping:"), (1, "milk"), (2, "oat"), (1, "bread")]
        )

    def test_one_line_pastes_into_the_bullet(self) -> None:
        self.open_trip()
        self.put_cursor(3, 4)
        data = QMimeData()
        data.setText(" and drink\n")
        self.editor.insertFromMimeData(data)
        self.assertEqual(self.editor.outline()[3], (0, "Food and drink"))

    def test_odd_bullets_on_the_clipboard_paste_as_text(self) -> None:
        self.editor.setFocus()
        for raw in (b"not json", b'{"a": 1}', b"[[0, 5]]", b'[["0", "x"]]', b"[[0]]", b"\xff"):
            with self.subTest(raw=raw):
                self.editor.set_outline(())
                data = QMimeData()
                data.setData(OUTLINE_MIME, raw)
                data.setText("plain")
                self.editor.insertFromMimeData(data)
                self.assertEqual(self.editor.outline(), [(0, "plain")])
        data = QMimeData()
        data.setData(OUTLINE_MIME, json.dumps([[9, "deep"], [-3, "x"]]).encode())
        self.editor.set_outline(())
        self.editor.insertFromMimeData(data)
        self.settle()
        self.assertEqual(self.editor.outline(), [(0, "deep"), (0, "x")], "levels kept possible")

    # ----- levels -----

    def test_tab_and_shift_tab_move_a_bullet_and_those_under_it(self) -> None:
        self.open_trip()
        self.put_cursor(3)
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.editor.outline()[3], (1, "Food"))
        self.put_cursor(1)
        self.key(Qt.Key.Key_Backtab)
        self.assertEqual(
            self.editor.outline(), [(0, "Pack"), (0, "tent"), (1, "pegs"), (1, "Food")]
        )
        self.key(Qt.Key.Key_Tab)  # Food is under tent now, so it moves too
        self.assertEqual(
            self.editor.outline(), [(0, "Pack"), (1, "tent"), (2, "pegs"), (2, "Food")]
        )
        self.assertTrue(self.notes.dirty)
        self.key(Qt.Key.Key_Z, CTRL)
        self.assertEqual(self.editor.outline()[1:3], [(0, "tent"), (1, "pegs")], "undone at once")

    def test_levels_stop_where_they_must(self) -> None:
        self.open_trip()
        self.put_cursor(0)
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.editor.outline()[0], (0, "Pack"), "the first bullet can't go in")
        self.put_cursor(2)
        for _ in range(3):
            self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.editor.outline()[2], (2, "pegs"), "one under the one above, most")
        self.editor.set_outline([(0, "a"), (1, "b"), (2, "c"), (3, "d"), (3, "e")])
        self.put_cursor(4)
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.editor.outline()[4], (3, "e"), "three under the top, most")

    def test_tab_moves_every_bullet_selected(self) -> None:
        self.editor.set_outline([(0, "a"), (0, "b"), (0, "c")])
        self.editor.setFocus()
        self.put_cursor(1)
        self.key(Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_Tab)
        self.assertEqual(self.editor.outline(), [(0, "a"), (1, "b"), (1, "c")])

    def test_enter_and_backspace_in_an_outline(self) -> None:
        self.open_trip()
        self.put_cursor(2, 4)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.editor.outline()[3], (2, ""), "a new bullet at the same level")
        self.key(Qt.Key.Key_Return)
        self.assertEqual(self.editor.outline()[3], (1, ""), "Enter on an empty one brings it out")
        QTest.keyClicks(self.editor, "poles")
        self.key(Qt.Key.Key_Home)
        self.key(Qt.Key.Key_Backspace)
        self.assertEqual(self.editor.outline()[3], (0, "poles"), "out a level first")
        self.key(Qt.Key.Key_Backspace)
        self.assertEqual(self.editor.outline()[2], (2, "pegspoles"), "then joined to the above")
        self.key(Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(len(self.editor.outline()), 5, "Shift+Enter starts a bullet too")

    def test_a_bullet_left_under_nothing_moves_up(self) -> None:
        self.open_trip()
        self.put_cursor(1)
        self.key(Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        self.key(Qt.Key.Key_Delete)  # tent and its break go: pegs is now under Pack
        self.settle()
        self.assertEqual(self.editor.outline()[:2], [(0, "Pack"), (1, "pegs")])

    # ----- saving, opening, the menu -----

    def test_levels_are_saved_and_shown_again(self) -> None:
        QTest.keyClicks(self.notes._title, "Trip")
        QTest.keyClick(self.notes._title, Qt.Key.Key_Return)
        self.assertTrue(self.editor.hasFocus(), "Enter in the title goes to the bullets")
        QTest.keyClicks(self.editor, "Pack")
        self.key(Qt.Key.Key_Return)
        self.key(Qt.Key.Key_Tab)
        QTest.keyClicks(self.editor, "tent")
        self.key(Qt.Key.Key_Return)
        self.notes.save()
        note = self.book.notes.all()[0]
        self.assertEqual(note.outline(), ((0, "Pack"), (1, "tent")), "the empty one is dropped")
        self.notes.new_note()
        self.assertEqual(self.editor.outline(), [(0, "")])
        (card,) = self.notes.saved_cards()
        lines = [label.text() for label in card.findChildren(QLabel)]
        self.assertIn("•  Pack\n   ◦  tent", lines, "the card shows the levels")
        self.notes.open_note(note)
        self.assertEqual(self.editor.outline(), [(0, "Pack"), (1, "tent")])
        self.assertFalse(self.notes.dirty, "opening a note changes nothing")
        self.editor.grab()  # the dots draw

    def test_the_menu_copies_and_deletes_a_bullet(self) -> None:
        from numbergoup.ui_qt.editors import outline_editor

        self.open_trip()
        self.editor.selectAll()
        event = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, self.point_in(1, 1), self.point_in(1, 1)
        )
        with choosing(outline_editor, "Copy"):
            self.editor.contextMenuEvent(event)
        self.assertEqual(len(self.copied()[1]), 4)
        with choosing(outline_editor, "Delete bullet"):
            self.editor.contextMenuEvent(event)
        self.settle()
        self.assertEqual(self.editor.outline(), [(0, "Pack"), (1, "pegs"), (0, "Food")])
        last = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, self.point_in(2, 1), self.point_in(2, 1)
        )
        with choosing(outline_editor, "Delete bullet"):
            self.editor.contextMenuEvent(last)
        self.assertEqual(self.editor.outline(), [(0, "Pack"), (1, "pegs")])
        self.editor.set_outline([(0, "only")])
        with choosing(outline_editor, "Delete bullet"):
            self.editor.contextMenuEvent(event)
        self.assertEqual(self.editor.outline(), [(0, "")])


COPY_THEN_EXIT = """
from PySide6.QtWidgets import QApplication
from numbergoup.palette import Background, Highlight, theme
from numbergoup.ui_qt.editors.outline_editor import OutlineEditor
app = QApplication([])
editor = OutlineEditor(theme(Background.MIDNIGHT, Highlight.GOLD))
editor.set_outline([(0, "Pack"), (1, "tent")])
editor.selectAll()
editor.copy()
print(QApplication.clipboard().text())
"""


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class CopyAtExitTests(unittest.TestCase):
    def test_copied_bullets_stay_on_the_clipboard_and_the_app_exits_cleanly(self) -> None:
        """Bullets on the clipboard as the app ends mustn't crash it (offscreen, as in CI).

        Qt frees the clipboard's data only after Python has stopped; data made in Python
        can't be freed then, so it's handed back as plain text first.
        """
        environment = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "NUMBERGOUP_SILENT": "1"}
        finished = subprocess.run(
            [sys.executable, "-c", COPY_THEN_EXIT],
            capture_output=True,
            text=True,
            env=environment,
            cwd=Path(__file__).resolve().parent.parent,
            timeout=60,
            check=False,
        )
        self.assertEqual(finished.returncode, 0, finished.stderr)
        self.assertEqual(finished.stdout.strip(), "- Pack\n  - tent")


if __name__ == "__main__":
    unittest.main()
