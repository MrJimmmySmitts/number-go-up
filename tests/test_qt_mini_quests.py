"""Tests for the Quest Board in the mini window (Qt), run offscreen: a quest's checklist in place.

Clicking a quest there shows its checklist in the page, at the first step still to
do, to tick off; the full page opens only from **Full page**. Narrow, the banner's
buttons keep all their words.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from qt_fakes import qt_app

    from numbergoup.ui_qt.quest_board.checklist import QuestChecklist
    from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
    from numbergoup.ui_qt.windows.mini import MiniWindow
    from numbergoup.ui_qt.windows.mini_tabs import QUEST_BOARD
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present, unlock
from sealbox.keys import ScryptCost

from numbergoup.domain.quest_board import STEP_XP
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
THURSDAY = date(2026, 12, 10)
STAGES = 6
STEPS_A_STAGE = 8
DONE = 11
"""Steps ticked before the tests: the first to do is the fourth of the second stage."""


def guide() -> str:
    """A long quest file, like an imported build guide: six stages of eight steps."""
    lines = ["# Build a witch", "A long guide, stage by stage.", ""]
    number = 0
    for stage in range(1, STAGES + 1):
        lines.append(f"## Act {stage}")
        for _ in range(STEPS_A_STAGE):
            number += 1
            lines.append(f"- [ ] Step {number}: do the thing that this step describes")
        lines.append("")
    return "\n".join(lines)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class MiniQuestBoardTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = ProfileStore(Path(folder.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database, clock=lambda: THURSDAY)
        self.addCleanup(unlock(self.book))
        path = Path(folder.name) / "witch.quest.md"
        path.write_text(guide(), encoding="utf-8")
        state = self.book.quest_board.import_file(path)
        self.quest_id = state.quest.id
        with database.transaction():
            for step in state.steps[:DONE]:
                self.book.quest_board.tick(step.id)
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.show()
        self.addCleanup(self.window.close)
        self.window.open_mini()
        self.mini: MiniWindow = present(self.window.mini)
        self.addCleanup(self.hide_mini)
        self.mini.show_page(QUEST_BOARD)
        self.settle()
        panel = self.mini.stack.currentWidget()
        assert isinstance(panel, QuestBoardPanel)
        self.panel = panel
        self.checklist: QuestChecklist = present(panel.checklist)

    def hide_mini(self) -> None:
        """Hide the mini window, if it's still there (closing it would quit)."""
        if self.window.mini is not None:
            self.window.mini.hide()

    def settle(self, seconds: float = 0.1) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def open_quest(self) -> None:
        (row,) = self.panel.rows()
        QTest.mouseClick(row, Qt.MouseButton.LeftButton)
        self.settle()

    def test_clicking_a_quest_shows_its_checklist_at_the_step_to_do(self) -> None:
        self.open_quest()
        self.assertIs(self.window.mini, self.mini, "the mini window stays")
        self.assertFalse(self.window.quest_open, "the full page doesn't open")
        self.assertTrue(self.panel.checklist_open)
        self.assertEqual(len(self.checklist.step_rows()), STAGES * STEPS_A_STAGE)
        current = present(self.checklist.current_row())
        self.assertEqual(
            current.step.title, f"Step {DONE + 1}: do the thing that this step describes"
        )
        self.assertEqual(current.step.stage, "Act 2")
        list_ = self.checklist.list
        self.assertGreater(list_.verticalScrollBar().value(), 0, "scrolled down to it")
        shown = list_.viewport().rect()
        at = current.mapTo(list_.viewport(), QPoint(0, 0))
        self.assertTrue(shown.contains(at), "the step to do is in view")
        self.assertTrue(shown.contains(at + QPoint(0, current.height() - 1)), "all of it")
        self.assertTrue(self.checklist.back.isVisible() and self.checklist.full.isVisible())
        self.assertFalse(self.panel.new_button.isVisible(), "the list's buttons give way")

    def test_ticking_a_step_in_the_checklist_earns_xp_and_the_way_back(self) -> None:
        self.open_quest()
        before = self.book.progress.character().total
        rows = self.checklist.step_rows()
        current = present(self.checklist.current_row())
        current.box.click()
        self.settle()
        self.assertEqual(self.book.progress.character().total, before + STEP_XP)
        self.assertIsNotNone(self.book.quest_board.quest(self.quest_id).steps[DONE].done)
        self.assertEqual(self.checklist.step_rows(), rows, "the same rows, not built again")
        self.assertTrue(current.box.isChecked())
        self.assertEqual(current.title.property("done"), True, "struck through")
        total = STAGES * STEPS_A_STAGE
        self.assertIn(f"{DONE + 1} of {total} steps", self.checklist.progress.text())
        self.assertEqual(present(self.checklist.current_row()).step.id, rows[DONE + 1].step.id)
        self.checklist.back.click()
        self.settle()
        self.assertFalse(self.panel.checklist_open)
        self.assertTrue(self.panel.new_button.isVisible())
        (row,) = self.panel.rows()
        self.assertEqual(row.share.text(), f"{DONE + 1} / {STAGES * STEPS_A_STAGE}")

    def test_esc_goes_back_to_the_list(self) -> None:
        self.open_quest()
        QTest.keyClick(self.checklist, Qt.Key.Key_Escape)
        self.settle()
        self.assertFalse(self.panel.checklist_open)

    def test_full_page_opens_the_quest_in_full_view(self) -> None:
        self.open_quest()
        self.checklist.full.click()
        self.settle()
        self.assertIsNone(self.window.mini, "back to full view")
        self.assertTrue(self.window.quest_open)
        self.assertEqual(present(self.window.pages).quest.title.text(), "Build a witch")

    def test_a_quest_deleted_elsewhere_goes_back_to_the_list(self) -> None:
        self.open_quest()
        self.book.quest_board.delete(self.quest_id)
        self.settle()
        self.panel.refresh()
        self.assertFalse(self.panel.checklist_open)
        self.assertEqual(self.panel.rows(), [])

    def test_no_button_cuts_its_words_short(self) -> None:
        def cut(buttons: list[QPushButton]) -> list[str]:
            shown = [button for button in buttons if button.isVisible()]
            self.assertTrue(shown)
            return [b.text() for b in shown if b.width() < b.sizeHint().width()]

        listing = self.panel.findChildren(QPushButton)
        self.assertEqual(cut(listing), [], "the list's buttons")
        self.assertTrue(self.panel.more_button.isVisible(), "the rest wait in More")
        self.open_quest()
        self.assertEqual(cut(self.panel.findChildren(QPushButton)), [], "the checklist's")

    def test_more_offers_forge_tome_and_import(self) -> None:
        with mock.patch.object(self.panel, "import_file") as importing:
            menu = self.panel.more_menu()
            self.assertEqual(
                [a.text() for a in menu.actions()],
                ["⚒ Quest Forge…", "📜 Quest Tome…", "Import…"],
            )
            menu.actions()[2].trigger()
        importing.assert_called_once()


if __name__ == "__main__":
    unittest.main()
