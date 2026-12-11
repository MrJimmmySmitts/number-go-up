"""Tests for the Quest Board (Qt), run offscreen: the panel, a quest's page, import and export."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest import mock

from checks import present, unlock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QLabel, QMessageBox
    from qt_fakes import choosing, qt_app

    from numbergoup.ui_qt.quest_board import files as files_module
    from numbergoup.ui_qt.quest_board import forge as forge_module
    from numbergoup.ui_qt.quest_board import page as page_module
    from numbergoup.ui_qt.quest_board import tome as tome_module
    from numbergoup.ui_qt.quest_board.dialogs import QuestDialog, StageDialog, StepDialog
    from numbergoup.ui_qt.quest_board.panel import QuestBoardPanel
    from numbergoup.wording.quest_board import NO_QUESTS
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.quest_board import STAGE_BONUS, STEP_XP
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
THURSDAY = date(2026, 12, 10)
CART = """\
# Launch the coffee cart
From a plan to the first weekend.

## Advice
- [ ] Book a mentor session
  45 minutes, free.

## Money
- [ ] Order the credit reports
- [ ] Write the budget
"""


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QuestBoardTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.folder = Path(self._dir.name)
        store = ProfileStore(self.folder, cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database, clock=lambda: THURSDAY)
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)
        self.panel: QuestBoardPanel = present(self.window.panels).quest_board
        self.panel.fit_to(short=False, narrow=False)
        self.page = present(self.window.pages).quest

    def status(self) -> str:
        return present(self.window._status).text()

    def import_cart(self) -> int:
        path = self.folder / "cart.quest.md"
        path.write_text(CART, encoding="utf-8")
        with mock.patch.object(files_module.QFileDialog, "getOpenFileName") as asked:
            asked.return_value = (str(path), "")
            self.panel.import_file()
        return self.book.quest_board.board()[0].quest.id

    def test_an_empty_board_says_how_to_start(self) -> None:
        self.assertEqual(self.panel.rows(), [])
        texts = [w.text() for w in self.panel.list.rows() if isinstance(w, QLabel)]
        self.assertEqual(texts, [NO_QUESTS])

    def test_importing_a_file_adds_the_quest_and_opens_it(self) -> None:
        self.import_cart()
        self.assertIn("Added the quest “Launch the coffee cart” (3 steps)", self.status())
        self.assertTrue(self.window.quest_open)
        self.assertEqual(self.page.title.text(), "Launch the coffee cart")
        self.assertEqual([r.step.title for r in self.page.step_rows()],
                         ["Book a mentor session", "Order the credit reports",
                          "Write the budget"])  # fmt: skip
        self.assertEqual(self.page.step_rows()[0].details.text(), "45 minutes, free.")
        (row,) = self.panel.rows()
        self.assertEqual((row.share.text(), row.next.text()),
                         ("0 / 3", "Next: Book a mentor session"))  # fmt: skip

    def test_a_bad_file_is_refused_in_the_status_line(self) -> None:
        path = self.folder / "bad.quest.md"
        path.write_bytes(b"not a quest\n")
        with mock.patch.object(files_module.QFileDialog, "getOpenFileName") as asked:
            asked.return_value = (str(path), "")
            self.panel.import_file()
        self.assertIn("Line 1", self.status())
        self.assertFalse(self.window.quest_open)
        self.assertEqual(self.book.quest_board.board(), [])

    def test_ticking_steps_earns_xp_and_redraws_the_board(self) -> None:
        quest_id = self.import_cart()
        before = self.book.progress.character().total
        rows = self.page.step_rows()
        with mock.patch.object(self.panel, "refresh") as panel_redrawn:
            rows[0].box.click()
            self.app.processEvents()
        panel_redrawn.assert_not_called()  # hidden behind the page: redrawn when it closes
        self.assertEqual(self.book.progress.character().total, before + STEP_XP + STAGE_BONUS)
        self.assertEqual(self.page.step_rows(), rows, "the same rows, not built again")
        self.assertTrue(rows[0].box.isChecked())
        self.assertEqual(rows[0].title.property("done"), True, "struck through")
        self.assertIn("1 of 3 steps", self.page.progress.text())
        self.window.close_quest()
        self.assertEqual(self.panel.rows()[0].share.text(), "1 / 3", "caught up on closing")
        self.window.open_quest(quest_id)
        self.page.step_rows()[0].box.click()  # and back
        self.app.processEvents()
        self.assertEqual(self.book.progress.character().total, before)

    def test_a_new_note_builds_its_row_again(self) -> None:
        self.import_cart()
        rows = self.page.step_rows()
        self.book.quest_board.set_notes(rows[1].step.id, "Ask the bank first")
        self.app.processEvents()
        again = self.page.step_rows()
        self.assertIsNot(again[1], rows[1], "its words changed: built again")
        self.assertEqual(again[1].notes.text(), "✎ Ask the bank first")

    def test_building_a_step_shows_nothing_as_a_window_of_its_own(self) -> None:
        # A label shown before it's in its row is a window for a moment; on Windows
        # making and unmaking those took over a second for a long quest.
        from PySide6.QtWidgets import QWidget

        from numbergoup.domain.quest_board import Step
        from numbergoup.ui_qt.quest_board.step_row import StepRow

        shown_alone: list[str] = []
        original = QWidget.setVisible

        def watched(widget: QWidget, visible: bool) -> None:
            if visible and widget.parent() is None:
                shown_alone.append(type(widget).__name__)
            original(widget, visible)

        step = Step(1, "Advice", 1.0, "Book a mentor", "45 minutes, https://example.org", None)
        step = replace(step, notes="Bring the plan", gate=True)
        with mock.patch.object(QWidget, "setVisible", watched):
            StepRow(step, lambda _row, _done: None, lambda _at, _step: None, self.window.colours)
        self.assertEqual(shown_alone, [])

    def test_making_a_quest_and_its_steps_by_hand(self) -> None:
        dialog = QuestDialog(self.window)
        dialog.title_field.setText("Plan the IT side")
        dialog.save()
        self.assertIsNotNone(dialog.made)
        self.window.open_quest(present(dialog.made))
        state = self.book.quest_board.quest(present(dialog.made))
        step = StepDialog(self.window, state)
        step.stage_field.setEditText("Setup")
        step.title_field.setText("Register an ABN")
        step.details_field.setPlainText("On abr.gov.au")
        step.save()
        self.app.processEvents()
        self.assertEqual([r.step.title for r in self.page.step_rows()], ["Register an ABN"])
        empty = StepDialog(self.window, self.book.quest_board.quest(present(dialog.made)))
        empty.save()  # no title: refused, and the window stays
        self.assertIn("can't be empty", self.status())

    def test_checkpoints_seal_later_stages_and_stages_get_days_and_tracks(self) -> None:
        quest_id = self.import_cart()
        with choosing(page_module, "Make it a checkpoint"):
            self.page.step_menu(QPoint(0, 0), self.page.step_rows()[0].step)
        self.app.processEvents()
        first, later, _ = self.page.step_rows()
        self.assertTrue(first.gate.isVisibleTo(first))
        self.assertFalse(later.box.isEnabled(), "sealed until the checkpoint is cleared")
        change = StepDialog(self.window, self.book.quest_board.quest(quest_id), first.step)
        change.notes_field.setPlainText("Sam said Thursday.")
        change.details_field.setPlainText("Book at https://example.org/mentor.")
        change.save()
        self.app.processEvents()
        first = self.page.step_rows()[0]
        self.assertEqual(first.notes.text(), "✎ Sam said Thursday.")
        self.assertIn('href="https://example.org/mentor"', first.details.text())
        state = self.book.quest_board.quest(quest_id)
        stage = StageDialog(self.window, state, state.stages[1])
        stage.set_due(date(2027, 2, 1))
        stage.track_field.setText("cart")
        stage.save()
        self.app.processEvents()
        headings = [w.text() for w in self.page.list.rows() if w.objectName() == "stageHeading"]
        self.assertIn("🔒 Money · 0 / 2 · cart · by 1 Feb 2027", headings)
        self.assertTrue(self.page.track_picker.isVisibleTo(self.page))
        self.page.track_picker.setCurrentText("cart")
        self.assertEqual([r.step.title for r in self.page.step_rows()],
                         ["Order the credit reports", "Write the budget"])  # fmt: skip
        self.page.track_picker.setCurrentText(page_module.ALL_TRACKS)
        self.page.step_rows()[0].box.click()
        self.app.processEvents()
        self.assertIn("Chapter complete", self.status())
        self.assertTrue(self.page.step_rows()[1].box.isEnabled())

    def test_the_main_quest_leads_the_bounty_board(self) -> None:
        self.addCleanup(unlock(self.book))
        quest_id = self.import_cart()
        column = present(self.window.panels).board.quest
        self.assertFalse(column.switch.isVisibleTo(column), "no Main Quest yet: challenges")
        self.page.toggle_main()
        self.app.processEvents()
        self.assertTrue(self.page.main_button.isChecked())
        self.assertIn("Main Quest", self.status())
        self.window.close_quest()  # the board, behind the page, catches up as it closes
        self.assertTrue(column.switch.isVisibleTo(column))
        self.assertEqual([r.step.title for r in column.step_rows()], ["Book a mentor session"])
        self.assertTrue(self.panel.rows()[0].title.text().startswith("⚔ "))
        before = self.book.progress.character().total
        column.step_rows()[0].done.click()
        self.app.processEvents()
        self.assertEqual(self.book.progress.character().total, before + STEP_XP + STAGE_BONUS)
        self.assertEqual(column.step_rows()[0].step.title, "Order the credit reports")
        self.assertEqual(self.book.quest_board.quest(quest_id).done, 1)
        self.window.open_quest(quest_id)
        self.page.toggle_main()
        self.window.close_quest()
        self.assertFalse(column.switch.isVisibleTo(column))

    def test_adding_a_quest_from_the_tome_opens_it(self) -> None:
        dialog = tome_module.TomeDialog(self.window)
        from numbergoup.quest_tome import tome

        key = tome()[0].key
        dialog.add_buttons[key].click()
        self.app.processEvents()
        self.assertIsNotNone(dialog.added)
        self.assertIn(f"Added the quest “{tome()[0].plan.title}”", self.status())
        with mock.patch.object(tome_module.TomeDialog, "exec", return_value=False):
            self.panel.open_tome()  # closed without adding: nothing opens
        self.assertFalse(self.window.quest_open)
        self.assertEqual(len(self.panel.rows()), 1)

    def test_the_forge_previews_the_plan_and_forges_it(self) -> None:
        dialog = forge_module.ForgeDialog(self.window)
        self.assertFalse(dialog.forge_button.isEnabled(), "no goal yet")
        self.assertIn("goal", dialog.preview.toPlainText())
        dialog.goal.setText("Open a bakery stall")
        dialog.pace.setCurrentIndex(2)  # more than five hours: a week a stage
        self.assertTrue(dialog.forge_button.isEnabled())
        self.assertIn("Shape the idea · by 17 Dec 2026", dialog.preview.toPlainText())
        dialog.set_by(THURSDAY)  # not after today
        self.assertFalse(dialog.forge_button.isEnabled())
        dialog.set_by(None)
        dialog.forge_button.click()
        self.app.processEvents()
        self.assertIsNotNone(dialog.made)
        self.assertIn("Forged the quest “Open a bakery stall”", self.status())
        self.assertEqual(self.book.quest_board.board()[0].quest.title, "Open a bakery stall")

    def test_exporting_writes_a_quest_file(self) -> None:
        quest_id = self.import_cart()
        target = self.folder / "out.quest.md"
        with mock.patch.object(files_module.QFileDialog, "getSaveFileName") as asked:
            asked.return_value = (str(target), "")
            self.page.export()
        self.assertTrue(target.read_text(encoding="utf-8").startswith("# Launch the coffee cart"))
        self.assertIn("out.quest.md", self.status())
        self.assertEqual(self.book.quest_board.quest(quest_id).total, 3)

    def test_deleting_a_step_and_the_quest(self) -> None:
        self.import_cart()
        with choosing(page_module, "Delete"):
            self.page.step_menu(QPoint(0, 0), self.page.step_rows()[0].step)
        self.app.processEvents()
        self.assertEqual(len(self.page.step_rows()), 2)
        with mock.patch.object(page_module.QMessageBox, "question") as question:
            question.return_value = QMessageBox.StandardButton.Yes
            self.page.delete()
        self.app.processEvents()
        self.assertFalse(self.window.quest_open)
        self.assertEqual(self.panel.rows(), [])

    def test_esc_and_the_way_back_return_to_the_square(self) -> None:
        self.import_cart()
        self.page.back.click()
        self.assertFalse(self.window.quest_open)


if __name__ == "__main__":
    unittest.main()
