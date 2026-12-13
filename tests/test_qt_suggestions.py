"""The desktop's suggestions once the dailies are done, and its duties done late."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any
from unittest import mock

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
    from qt_fakes import qt_app

    from numbergoup.ui_qt.bounty.suggestions import SuggestionRow
    from numbergoup.ui_qt.gallery.task_card import TaskCard
    from numbergoup.ui_qt.main_window.completion import complete_held
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import weekday_bit
from numbergoup.domain.skills import DEFAULT_SKILL
from numbergoup.pocket.words import OTHER_IDEAS
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
FRIDAY = date(2026, 12, 11)
WEDNESDAY = date(2026, 12, 9)
QUESTION = "numbergoup.ui_qt.main_window.completion.QMessageBox.question"


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class SuggestionAndLateTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database, _ = ProfileStore(Path(folder.name), cost=CHEAP).create("Jim", "correct horse")
        self.book = Book(database, clock=lambda: FRIDAY)
        self.daily = self.book.tasks.add("Feed the cat", Rarity.COMMON, (DEFAULT_SKILL,))
        self.bins = self.book.tasks.add(
            "Bins out", Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(WEDNESDAY)
        )
        from numbergoup.ui_qt.app import MainWindow

        self.window: Any = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.addCleanup(self.window.close)
        self.app.processEvents()

    @property
    def tasks(self) -> Any:
        return present(self.window.panels).board.tasks

    def suggestions(self) -> list[SuggestionRow]:
        return [row for row in self.tasks.rows.rows() if isinstance(row, SuggestionRow)]

    def test_suggestions_show_only_once_the_dailies_are_done(self) -> None:
        self.assertEqual(self.suggestions(), [], "not while a daily is left")
        self.book.tasks.log(self.daily.id)
        self.app.processEvents()
        shown = self.suggestions()
        self.assertEqual([row.item for row in shown], self.book.suggestions.today())

    def test_ticking_one_off_logs_it_and_other_ideas_deal_more(self) -> None:
        self.book.tasks.log(self.daily.id)
        self.app.processEvents()
        first = self.suggestions()[0]
        title = first.item.title
        first.done.click()
        self.app.processEvents()
        done = next(s for s in self.book.tasks.states() if s.task.title == title)
        self.assertTrue(done.done_today)
        self.assertNotIn(title, [row.item.title for row in self.suggestions()])
        before = [row.item for row in self.suggestions()]
        other = next(
            b for b in self.tasks.rows.findChildren(QPushButton) if OTHER_IDEAS in b.text()
        )
        other.click()
        self.app.processEvents()
        self.assertNotEqual([row.item for row in self.suggestions()], before)

    def late_card(self) -> TaskCard:
        self.tasks.switch.buttons["duties"].click()
        self.app.processEvents()
        return next(
            row
            for row in self.tasks.rows.rows()
            if isinstance(row, TaskCard) and row.task.id == self.bins.id
        )

    def test_a_missed_duty_is_not_locked_but_asks_before_it_is_done(self) -> None:
        card = self.late_card()
        self.assertIsNone(card.locked)
        self.assertEqual(card.late, "was due Wednesday")
        page = self.window.centralWidget()
        no, yes = QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes
        with mock.patch(QUESTION, return_value=no) as asked:
            complete_held(self.window, page, card)
        self.assertIn("Bins out was due Wednesday", asked.call_args.args[2])
        self.assertFalse(self.book.tasks.weekly_duties()[0].done, "not done when told no")
        card = self.late_card()
        with mock.patch(QUESTION, return_value=yes):
            complete_held(self.window, page, card)
        self.assertTrue(self.book.tasks.weekly_duties()[0].done, "done late, for Wednesday")


if __name__ == "__main__":
    unittest.main()
