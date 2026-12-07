"""Tests for the Adventurer's Board's views and for placing copies of a panel, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from checks import of_type, present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app

    from numbergoup.ui_qt.gallery.adventurers import AdventurersBoard, ViewSwitch, view_setting
    from numbergoup.ui_qt.gallery.board import GalleryBoard
    from numbergoup.ui_qt.gallery.challenges import ChallengeStrip
    from numbergoup.ui_qt.quests.panel import SideQuestsPanel
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import DEFAULT, PanelKind

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class BoardCopyTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = self.store.create("Jim", PASSWORD)
        self.profile_id = self.store.profiles()[0].id
        self.window = self.open(Book(database))

    def open(self, book: Book):  # type: ignore[no-untyped-def]
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(book)
        window.resize(1900, 1000)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: window.close() if window.isVisible() else None)
        return window

    def reopen(self):  # type: ignore[no-untyped-def]
        self.window.close()
        self.app.processEvents()
        self.window = self.open(Book(self.store.unlock(self.profile_id, PASSWORD)))
        return self.window

    def boards(self) -> list[AdventurersBoard]:
        return list(present(self.window.panels).boards)

    def add(self, label: str) -> None:
        menu = self.window.title_bar.add_menu
        action = next(a for a in menu.actions() if a.text() == label)
        action.trigger()
        self.app.processEvents()

    # ----- the board's views -----

    def test_a_new_profile_has_one_board_on_daily_tasks(self) -> None:
        (board,) = self.boards()
        self.assertEqual(board.view_key, "daily")
        self.assertIsInstance(board.view, GalleryBoard)
        self.assertEqual(list(board.views), ["daily"], "the other views wait to be shown")

    def test_the_switch_changes_the_view_and_it_is_remembered(self) -> None:
        (board,) = self.boards()
        switch = present(board.view.findChild(ViewSwitch))
        self.assertEqual(list(switch.buttons), ["daily", "duties", "challenges"])
        self.assertEqual(
            [b.text() for b in switch.buttons.values()], ["Daily", "Weekly", "Challenges"]
        )
        board.show_view("duties")
        self.assertIsInstance(board.view, GalleryBoard)
        self.assertEqual(board.view_key, "duties")
        board.show_view("challenges")
        self.assertIsInstance(board.view, ChallengeStrip)
        self.assertEqual(self.window.book.setting(view_setting("board"), ""), "challenges")
        for view in board.views.values():  # every view's switch agrees
            switch = present(view.findChild(ViewSwitch))
            on = [key for key, button in switch.buttons.items() if button.isChecked()]
            self.assertEqual(on, ["challenges"])
        (board,) = self.reopen().panels.boards
        self.assertEqual(board.view_key, "challenges", "opens on the view it showed")

    def test_clicking_a_switch_button_changes_the_view(self) -> None:
        (board,) = self.boards()
        present(board.view.findChild(ViewSwitch)).buttons["duties"].click()
        self.assertEqual(board.view_key, "duties")
        self.assertIs(board.currentWidget(), board.view)

    def test_a_stored_view_that_isnt_one_is_ignored(self) -> None:
        for stored in ("'; DROP TABLE settings; --", "", "x" * 10_000):
            self.window.book.set_setting(view_setting("board"), stored)
            (board,) = self.reopen().panels.boards
            self.assertEqual(board.view_key, "daily", stored[:20])
        board.show_view("nonsense")
        self.assertEqual(board.view_key, "daily")

    def test_only_the_view_showing_is_redrawn(self) -> None:
        (board,) = self.boards()
        board.show_view("duties")
        daily = of_type(board.views["daily"], GalleryBoard)
        with mock.patch.object(daily, "refresh") as redrawn:
            board.refresh()
            redrawn.assert_not_called()
            board.show_view("daily")
            redrawn.assert_called_once()
            board.show_view("duties")
            board.show_view("daily")
            redrawn.assert_called_once()  # not stale any more

    def test_an_old_task_panel_opens_as_a_board_on_its_view(self) -> None:
        old = '{"format":2,"panels":[{"panel":"challenges","column":0,"row":4,"size":"wide"}]}'
        self.window.book.set_setting("tavern.layout", old)
        (board,) = self.reopen().panels.boards
        self.assertEqual((board.name, board.view_key), ("challenges", "challenges"))
        self.assertIsInstance(board.view, ChallengeStrip)

    # ----- copies -----

    def test_add_panel_shows_in_unlock_mode_with_the_repeatable_kinds(self) -> None:
        bar = self.window.title_bar
        self.assertFalse(bar.add.isVisible())
        self.window.set_unlocked(True)
        self.assertTrue(bar.add.isVisible())
        self.assertEqual(
            [a.text() for a in bar.add_menu.actions()],
            [k.label for k in PanelKind if k.repeatable],
        )

    def test_a_copy_of_the_board_shows_its_own_view(self) -> None:
        self.window.set_unlocked(True)
        self.add("Adventurer's Board")
        first, second = self.boards()
        self.assertEqual(second.name, "board-2")
        self.assertTrue(present(self.window.panels).grid.slots["board-2"].isVisible())
        second.show_view("challenges")
        self.assertEqual((first.view_key, second.view_key), ("daily", "challenges"))
        self.window.set_unlocked(False)
        first, second = self.reopen().panels.boards
        self.assertEqual((first.view_key, second.view_key), ("daily", "challenges"), "kept")

    def test_a_copy_of_side_quests(self) -> None:
        self.window.set_unlocked(True)
        self.add("Side Quests")
        panels = present(self.window.panels)
        self.assertEqual(len(panels.quests), 2)
        self.assertIsInstance(panels.grid.slots["taproom-2"].panel, SideQuestsPanel)

    def test_remove_shows_only_while_there_are_copies(self) -> None:
        self.window.set_unlocked(True)
        slots = present(self.window.panels).grid.slots
        self.assertFalse(slots["board"].cover.remove_button.isVisible(), "the only one")
        self.add("Adventurer's Board")
        self.assertTrue(slots["board"].cover.remove_button.isVisible())
        self.assertTrue(slots["board-2"].cover.remove_button.isVisible())
        self.assertFalse(slots["journal"].cover.remove_button.isVisible())
        slots["board"].cover.remove_button.click()
        self.app.processEvents()
        self.assertNotIn("board", slots)
        self.assertEqual([b.name for b in self.boards()], ["board-2"])
        self.assertFalse(slots["board-2"].cover.remove_button.isVisible(), "the last one now")

    def test_a_singleton_or_no_room_is_refused_with_a_reason(self) -> None:
        self.window.set_unlocked(True)
        with mock.patch("numbergoup.ui_qt.main_window.layout.QApplication.beep"):
            self.window.add_panel(PanelKind.JOURNAL)
            self.assertIn("only be shown once", self.window._status.text())
            with (
                mock.patch("numbergoup.square.layout.MAX_ROWS", 4),
                mock.patch("numbergoup.square.arrange.MAX_ROWS", 4),
            ):
                self.window.add_panel(PanelKind.BOARD)
        self.assertIn("no room left", self.window._status.text())
        self.assertEqual(len(self.boards()), 1)

    def test_reset_takes_the_copies_away(self) -> None:
        self.window.set_unlocked(True)
        self.add("Adventurer's Board")
        self.add("Side Quests")
        self.window.title_bar.reset.click()
        self.app.processEvents()
        self.assertEqual(self.window.layout_shown, DEFAULT)
        self.assertEqual(set(present(self.window.panels).grid.slots), {p.name for p in DEFAULT})


if __name__ == "__main__":
    unittest.main()
