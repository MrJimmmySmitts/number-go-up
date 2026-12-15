"""Tests for the Bounty Board (Qt) and for taking panels away and putting them back."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any
from unittest import mock

from checks import add_default_tasks, import_quest, present, unlock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app

    from numbergoup.ui_qt.bounty.board import THREE_COLUMNS, TWO_COLUMNS, BountyBoard
    from numbergoup.ui_qt.bounty.task_list import LIST_SETTING
    from numbergoup.ui_qt.widgets.ring_button import RingButton
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import DEFAULT, PanelKind

CHEAP = ScryptCost(n=2**10)
PASSWORD = "correct horse"
FRIDAY = date(2026, 12, 11)
QUEST = (
    "# Launch the cart\n"
    "## Advice\n- [ ] Book a mentor\n  Ask about permits.\n"
    "- [ ] Write your questions\n"
    "## Loan\n- [ ] Order credit reports\n"
)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class BountyBoardTests(unittest.TestCase):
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
        book = Book(database, clock=lambda: FRIDAY)
        add_default_tasks(book)
        self.window = self.open(book)

    def open(self, book: Book) -> Any:
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(book)
        if window.survey_open:
            window.close_survey()
        window.resize(1900, 1000)
        window.show()
        self.app.processEvents()
        self.addCleanup(lambda: window.close() if window.isVisible() else None)
        return window

    def reopen(self) -> Any:
        self.window.close()
        self.app.processEvents()
        book = Book(self.store.unlock(self.profile_id, PASSWORD), clock=lambda: FRIDAY)
        self.window = self.open(book)
        return self.window

    @property
    def board(self) -> BountyBoard:
        return present(self.window.panels).board

    def add(self, label: str) -> None:
        bar = self.window.title_bar
        bar.paint_add_menu()
        action = next(a for a in bar.add_menu.actions() if a.text() == label)
        action.trigger()
        self.app.processEvents()

    # ----- the board -----

    def test_one_board_has_the_challenges_the_dailies_and_the_tools(self) -> None:
        board = self.board
        self.assertEqual(board.columns, 3)
        self.assertTrue(board.quest.isVisible() and board.tools.isVisible())
        self.assertFalse(board.quest.switch.isVisible(), "no Main Quest: only the challenges")
        self.assertTrue(board.quest.cards(), "today's challenges")
        self.assertEqual(board.tasks.list_key, "daily")
        self.assertTrue(board.tasks.cards())
        self.assertEqual(
            [b.text() for b in board.tasks.switch.buttons.values()],
            ["Dailies", "Weeklies", "Monthlies", "Yearlies"],
        )
        texts = {b.text() for b in board.tools.findChildren(type(board.tools.new))}
        self.assertTrue({"＋ New task…", "Routine survey", "One question"} <= texts)

    def test_the_dailies_come_first_then_the_quest_then_the_tools(self) -> None:
        board = self.board
        board.fit_width(THREE_COLUMNS)
        self.app.processEvents()
        lefts = [column.x() for column in (board.tasks, board.quest, board.tools)]
        self.assertLess(lefts[0], lefts[1], "the list, then the quest column")
        self.assertLess(lefts[1], lefts[2], "then the tools")
        cards = board.cards()
        self.assertEqual(cards[: len(board.tasks.cards())], board.tasks.cards(), "list first")

    def test_the_columns_follow_the_width(self) -> None:
        board = self.board
        for width, columns in ((THREE_COLUMNS, 3), (THREE_COLUMNS - 1, 2), (TWO_COLUMNS - 1, 1)):
            board.fit_width(width)
            self.assertEqual(board.columns, columns, width)
            self.assertEqual(board.quest.isVisibleTo(board), columns >= 2)
            self.assertEqual(board.tools.isVisibleTo(board), columns == 3)
            self.assertTrue(board.tasks.isVisibleTo(board), "the list always shows")

    def test_the_weeklies_toggle_is_remembered_and_a_hostile_one_ignored(self) -> None:
        self.board.tasks.switch.buttons["duties"].click()
        self.assertEqual(self.board.tasks.list_key, "duties")
        self.assertEqual(self.reopen().panels.board.tasks.list_key, "duties", "kept")
        for stored in ("'; DROP TABLE settings; --", "", 7, "x" * 10_000):
            self.window.book.set_setting(LIST_SETTING, stored)
            self.assertEqual(self.reopen().panels.board.tasks.list_key, "daily")

    def test_quick_add_adds_a_common_daily(self) -> None:
        tasks = self.board.tasks
        tasks.quick_add.setText("Juggle three balls")
        tasks.quick_add.returnPressed.emit()
        self.app.processEvents()
        self.assertEqual(tasks.quick_add.text(), "")
        found = [
            s for s in self.window.book.tasks.find("Juggle") if s.task.title.startswith("Jug")
        ]
        self.assertEqual(found[0].task.rarity.value, "common")
        tasks.quick_add.setText("   ")
        tasks.add()
        self.assertEqual(len(self.window.book.tasks.find("Juggle")), len(found), "blank: nothing")

    def test_the_tools_open_the_survey_and_a_new_task(self) -> None:
        tools = self.board.tools
        with mock.patch.object(self.window, "open_survey") as survey:
            tools.survey.click()
            tools.one.menu().actions()[0].trigger()
        self.assertEqual(survey.call_count, 2)
        self.assertEqual(len(survey.call_args.args), 1, "one question, by its key")
        with mock.patch.object(self.window, "new_task") as new_task:
            tools.new.click()
        new_task.assert_called_once()

    def test_the_main_quest_shows_its_stage_and_ticks_steps_off(self) -> None:
        book = self.window.book
        self.addCleanup(unlock(book))
        state = import_quest(book.quest_board, QUEST)
        book.quest_board.set_main(state.quest.id)
        self.app.processEvents()
        column = self.board.quest
        column.refresh()
        self.assertTrue(column.switch.isVisible())
        rows = column.step_rows()
        self.assertEqual([r.step.title for r in rows], ["Book a mentor", "Write your questions"])
        self.assertIn("Advice", column.stage_label.text())
        self.assertIn("Ask about permits.", rows[0].toolTip())
        self.assertIsInstance(rows[0].done, RingButton, "an open ring, as on the task cards")
        self.assertFalse(rows[0].done.done, "open until it's clicked")
        self.assertEqual(rows[0].done.text(), "", "no tick showing before it's done")
        rows[0].done.click()
        self.app.processEvents()
        column.refresh()
        self.assertEqual([r.step.title for r in column.step_rows()], ["Write your questions"])
        column.step_rows()[0].done.click()
        self.app.processEvents()
        column.refresh()
        self.assertIn("Loan", column.stage_label.text(), "on to the next stage")
        column.switch.buttons["challenges"].click()
        self.assertTrue(column.cards(), "a peek at the challenges")
        with mock.patch.object(self.window, "open_quest") as opened:
            column.switch.buttons["quest"].click()
            column.quest_title.click()
        opened.assert_called_once_with(state.quest.id)

    # ----- one of each panel -----

    def test_add_panel_offers_only_panels_taken_away(self) -> None:
        bar = self.window.title_bar
        self.window.set_unlocked(True)
        bar.paint_add_menu()
        self.assertEqual([a.text() for a in bar.add_menu.actions()], [k.label for k in PanelKind])
        self.assertFalse(any(a.isEnabled() for a in bar.add_menu.actions()), "all placed")
        slots = present(self.window.panels).grid.slots
        self.assertTrue(slots["journal"].cover.remove_button.isVisible())
        slots["journal"].cover.remove_button.click()
        self.app.processEvents()
        self.assertFalse(slots["journal"].isVisible())
        bar.paint_add_menu()
        self.assertEqual([a.text() for a in bar.add_menu.actions() if a.isEnabled()], ["Journal"])
        self.window.set_unlocked(False)
        self.assertNotIn(PanelKind.JOURNAL, {p.kind for p in self.reopen().layout_shown})
        self.window.set_unlocked(True)
        self.add("Journal")
        self.assertTrue(present(self.window.panels).grid.slots["journal"].isVisible())

    def test_a_second_of_a_panel_is_refused(self) -> None:
        self.window.set_unlocked(True)
        with mock.patch("numbergoup.ui_qt.main_window.layout.QApplication.beep"):
            self.window.add_panel(PanelKind.BOARD)
        self.assertIn("only be shown once", self.window._status.text())

    def test_reset_puts_every_panel_back(self) -> None:
        self.window.set_unlocked(True)
        present(self.window.panels).grid.slots["board"].cover.remove_button.click()
        self.window.title_bar.reset.click()
        self.app.processEvents()
        self.assertEqual(self.window.layout_shown, DEFAULT)
        self.assertTrue(present(self.window.panels).grid.slots["board"].isVisible())

    def test_an_old_layout_with_copies_opens_with_one_board(self) -> None:
        old = (
            '{"format":3,"panels":['
            '{"panel":"board","name":"board","column":0,"row":0,"size":"square"},'
            '{"panel":"board","name":"board-2","column":2,"row":0,"size":"wide"},'
            '{"panel":"routine","name":"routine","column":2,"row":1,"size":"wide"},'
            '{"panel":"taproom","name":"taproom","column":0,"row":2,"size":"wide"},'
            '{"panel":"taproom","name":"taproom-2","column":2,"row":2,"size":"wide"}]}'
        )
        self.window.book.set_setting("tavern.layout", old)
        layout = self.reopen().layout_shown
        self.assertEqual(len(layout.of_kind(PanelKind.BOARD)), 1)
        self.assertEqual(len(layout.of_kind(PanelKind.QUESTS)), 1)
        self.assertEqual(present(layout.get("board")).size.key, "square", "the first one kept")


if __name__ == "__main__":
    unittest.main()
