"""Tests for the Library's page and the Taproom's blueprints in the Qt main window, offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.library import GAP, Puzzle, Tome
from numbergoup.games.taproom import Room
from numbergoup.games.upgrades import Upgrade
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.library import NOT_BUILT
from numbergoup.vault import ScryptCost

if TYPE_CHECKING:
    from numbergoup.ui_qt.games.library.page import LibraryPage

CHEAP = ScryptCost(n=2**10)
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)
TITLES = iter(f"Read chapter {n} of the long report" for n in range(1000))
ONE_TO_GO = [1, 2, 3, 4, 5, 6, 7, GAP, 8]  # sliding the 8 left solves it


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class LibraryWindowTests(unittest.TestCase):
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
        self.now = START
        self.book = Book(database, now=lambda: self.now)
        self.window = MainWindow(self.book)
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)

    def status(self) -> str:
        return present(self.window._status).text()

    def earn(self, tasks: int) -> None:
        for _ in range(tasks):
            task = self.book.tasks.add(next(TITLES), Rarity.LEGENDARY, (Skill.WITS,))
            self.window.call(self.book.tasks.log, task.id)

    def open_library(self) -> LibraryPage:
        self.earn(5)
        self.book.taproom.buy(Room.LIBRARY)
        self.window.open_library()
        self.assertTrue(self.window.library_open)
        return present(self.window.library_page)

    def one_to_go(self) -> Puzzle:
        page = present(self.window.library_page)
        page.puzzle = Puzzle(Tome.PRIMER, list(ONE_TO_GO))
        page.refresh()
        return page.puzzle

    def test_the_library_opens_from_its_room_card_and_esc_goes_back(self) -> None:
        self.window.open_library()
        self.assertFalse(self.window.library_open)
        self.assertIn(NOT_BUILT, self.status())
        self.earn(5)
        self.book.taproom.buy(Room.LIBRARY)
        self.window.open_taproom()
        card = next(c for c in present(self.window.taproom_page).cards if c.room is Room.LIBRARY)
        present(card.enter).click()
        self.assertTrue(self.window.library_open)
        page = present(self.window.library_page)
        QTest.keyClick(page, Qt.Key.Key_Escape)
        self.assertTrue(self.window.taproom_open)
        self.window.close_library()  # not showing: nothing happens
        self.assertTrue(self.window.taproom_open)

    def test_starting_and_solving_a_puzzle_with_a_click(self) -> None:
        page = self.open_library()
        self.assertFalse(page.board.isVisible())
        self.assertIn("Start", page.action.text())
        QTest.keyClick(page, Qt.Key.Key_Space)
        self.assertIsNotNone(page.puzzle)
        self.assertTrue(page.board.isVisible())
        self.assertEqual(len(page.board.tiles), 9)
        self.assertEqual(page.action.text(), "Give up")
        self.assertTrue(all(not b.isEnabled() for b in page.tome_buttons.values()))
        self.one_to_go()
        enabled = [i for i, tile in enumerate(page.board.tiles) if tile.isEnabled()]
        self.assertEqual(enabled, [1, 4, 6, 8], "blocks in line with the gap (runs push)")
        QTest.mouseClick(page.board.tiles[8], Qt.MouseButton.LeftButton)
        self.assertTrue(present(page.puzzle).solved)
        self.assertIn("Solved! Primer solved in 1 move", self.status())
        self.assertIn("1 blueprint", page.blueprints.text())
        self.assertEqual(self.book.library.state().solved_today, 1)
        self.assertIn("Next puzzle", page.action.text())
        self.assertIn("8 of 8 blocks in place", page.heading.text())
        page.slide(0)  # a solved board doesn't move
        self.assertEqual(present(page.puzzle).moves, 1)

    def test_arrow_keys_slide_and_space_waits_while_solving(self) -> None:
        page = self.open_library()
        puzzle = self.one_to_go()
        QTest.keyClick(page, Qt.Key.Key_Space)  # a puzzle is under way: Space does nothing
        self.assertIs(page.puzzle, puzzle)
        QTest.keyClick(page, Qt.Key.Key_Right)  # the 7 slides right: further from solved
        self.assertEqual(puzzle.tiles[6:], [GAP, 7, 8])
        self.assertEqual(page.moves.text(), "1 move")
        QTest.keyClick(page, Qt.Key.Key_Up)  # nothing below the gap
        QTest.keyClick(page, Qt.Key.Key_Left)
        QTest.keyClick(page, Qt.Key.Key_Left)
        self.assertTrue(puzzle.solved)
        self.assertEqual(page.moves.text(), "3 moves")
        QTest.keyClick(page, Qt.Key.Key_Down)  # solved: nothing more moves
        self.assertEqual(puzzle.moves, 3)

    def test_after_the_daily_limit_solves_are_practice(self) -> None:
        page = self.open_library()
        for _ in range(self.book.library.state().daily_solves):
            self.book.library.keep(Puzzle(Tome.PRIMER, [1, 2, 3, 4, 5, 6, 7, 8, GAP]))
        page.refresh()
        self.assertIn("are solved: more are practice", page.today_text.text())
        blueprints = self.book.library.state().blueprints
        self.one_to_go()
        page.nudge((0, -1))
        self.assertIn("Practice: solved in 1 move.", page.result.text())
        self.assertEqual(self.book.library.state().blueprints, blueprints)

    def test_giving_up_and_choosing_a_tome(self) -> None:
        page = self.open_library()
        state = self.book.library.state()
        for tome_state in state.tomes:
            button = page.tome_buttons[tome_state.tome]
            self.assertEqual(button.property("locked"), tome_state.reason is not None)
            self.assertIn(f"{tome_state.tome.size}×{tome_state.tome.size}", button.toolTip())
        page.next_puzzle()
        page.choose(Tome.CODEX)  # not while a puzzle is under way
        self.assertIs(page.tome, Tome.PRIMER)
        page.act()
        self.assertIsNone(page.puzzle)
        self.assertIn("Put back on the shelf", page.result.text())
        page.give_up()  # nothing under way: nothing to do
        page.choose(Tome.CODEX)  # locked at this Wits level: refresh puts it back
        self.assertIs(page.tome, Tome.PRIMER)
        self.assertEqual(self.book.setting("library.tome", None), Tome.CODEX.key)
        page.next_puzzle()  # the Codex was refused, so a Primer puzzle
        self.assertIs(present(page.puzzle).tome, Tome.PRIMER)

    def test_the_action_button_and_problems_saving(self) -> None:
        from numbergoup.domain.errors import UserError

        page = self.open_library()
        page.act()  # nothing under way: the button starts a puzzle
        self.assertIsNotNone(page.puzzle)
        self.one_to_go()
        library = self.book.library
        with (
            mock.patch.object(library, "keep", side_effect=UserError("Locked.")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.slide(8)
        self.assertIn("Locked.", self.status())
        self.assertEqual(page.result.text(), "", "nothing claimed")
        self.assertEqual(library.state().solved_today, 0)
        heading = page.wits_text.text()
        with (
            mock.patch.object(library, "state", side_effect=OSError("disk")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.refresh()  # the problem is reported; the page keeps what it showed
        self.assertEqual(page.wits_text.text(), heading)

    def test_a_refused_puzzle_changes_nothing(self) -> None:
        page = self.open_library()
        page.tome = Tome.CODEX  # as if Wits had dropped since it was chosen
        page.next_puzzle()
        self.assertIsNone(page.puzzle)
        self.assertIn("Wits level 10", self.status())

    def test_the_taproom_shows_blueprints_and_what_upgrades_need(self) -> None:
        self.open_library()
        self.book.library.keep(Puzzle(Tome.PRIMER, [1, 2, 3, 4, 5, 6, 7, 8, GAP]))
        self.window.open_taproom()
        page = present(self.window.taproom_page)
        self.assertIn("1 blueprint from the Library", page.fittings.text())
        self.assertIn("blueprints", page.upgrades_note.text())
        from PySide6.QtWidgets import QLabel

        from numbergoup.ui_qt.games.taproom.upgrade_card import price_text

        self.assertNotIn("blueprint", price_text(Upgrade.BARRELS))
        self.assertIn("3 blueprints", price_text(Upgrade.SIGN))
        sign = next(card for card in page.upgrade_cards if card.upgrade is Upgrade.SIGN)
        self.assertIn(
            price_text(Upgrade.SIGN), [label.text() for label in sign.findChildren(QLabel)]
        )
        self.assertIn("fittings", present(sign.fit).toolTip())


if __name__ == "__main__":
    unittest.main()
