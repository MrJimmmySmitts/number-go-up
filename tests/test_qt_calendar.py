"""Tests for the Calendar panel in the Town Square (Qt), run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from checks import present

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from qt_fakes import qt_app

    from numbergoup.ui_qt.calendar.agenda import NOTHING_ON, EventRow
    from numbergoup.ui_qt.calendar.panel import CalendarPanel
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.square.layout import Size

CHEAP = ScryptCost(n=2**10)
MONDAY = date(2026, 12, 7)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class CalendarPanelTests(unittest.TestCase):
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
        self.book = Book(database, clock=lambda: MONDAY)
        self.book.tasks.add("Put the bins out", Rarity.COMMON, [next(iter(Skill))], weekdays=1)
        self.book.calendar.add_event(MONDAY, "Dentist", "2:30pm")
        self.book.journal.add(MONDAY, "Walked to the market")
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)
        self.panel: CalendarPanel = present(self.window.panels).calendar

    def cell(self, day: date):  # type: ignore[no-untyped-def]
        return self.panel.month.cells[self.panel.month.dates.index(day)]

    def texts(self) -> list[str]:
        return [row.text() for row in self.panel.agenda.rows()]  # type: ignore[attr-defined]

    def test_it_opens_on_today_with_the_month_marked(self) -> None:
        self.assertTrue(present(self.window.panels).grid.slots["calendar"].isVisible())
        self.assertEqual(self.panel.title.text(), "December 2026")
        today = self.cell(MONDAY)
        self.assertTrue(today.isChecked())
        self.assertTrue(today.property("today"))
        self.assertEqual(today.text(), "7\n◆ ○1 ✎")
        self.assertIn("Dentist", today.toolTip())
        self.assertTrue(self.cell(date(2026, 11, 30)).property("other"), "November's Monday")
        self.assertEqual(self.cell(date(2026, 12, 8)).text(), "8", "nothing on")
        self.assertEqual(self.panel.agenda.heading.text(), "MONDAY 7 DECEMBER 2026")
        self.assertEqual(
            self.texts(),
            ["◆  14:30   Dentist", "○  Put the bins out", "✎  1 bullet in the journal"],
        )

    def test_picking_a_day_shows_what_is_on_it(self) -> None:
        self.cell(date(2026, 12, 8)).click()
        self.assertEqual(self.panel.picked, date(2026, 12, 8))
        self.assertEqual(self.texts(), [NOTHING_ON])
        self.cell(date(2026, 12, 14)).click()
        self.assertEqual(self.texts(), ["○  Put the bins out"], "due again next Monday")

    def test_adding_an_event_from_the_agenda(self) -> None:
        agenda = self.panel.agenda
        self.cell(date(2026, 12, 10)).click()
        QTest.keyClicks(agenda.time_field, "7pm")
        QTest.keyClicks(agenda.title_field, "Guild meeting")
        QTest.keyClick(agenda.title_field, Qt.Key.Key_Return)
        self.assertEqual(self.texts(), ["◆  19:00   Guild meeting"])
        self.assertEqual((agenda.time_field.text(), agenda.title_field.text()), ("", ""))
        self.assertIn("◆", self.cell(date(2026, 12, 10)).text())
        QTest.keyClick(agenda.title_field, Qt.Key.Key_Return)  # nothing typed: nothing added
        self.assertEqual(len(self.book.calendar.on(date(2026, 12, 10)).events), 1)

    def test_a_time_that_isnt_one_is_refused_and_what_was_typed_stays(self) -> None:
        agenda = self.panel.agenda
        agenda.time_field.setText("25:00")
        agenda.title_field.setText("Lunch")
        agenda.add()
        self.assertIn("Write the time", present(self.window._status).text())
        self.assertEqual((agenda.time_field.text(), agenda.title_field.text()), ("25:00", "Lunch"))
        self.assertEqual(len(self.book.calendar.on(MONDAY).events), 1)

    def test_changing_and_deleting_an_event(self) -> None:
        agenda = self.panel.agenda
        row = next(r for r in agenda.rows() if isinstance(r, EventRow))
        agenda.change(row.entry, day=date(2026, 12, 9), title="Dentist", time="15:00")
        self.assertEqual(self.texts()[0], "○  Put the bins out", "gone from Monday")
        self.cell(date(2026, 12, 9)).click()
        (row,) = [r for r in agenda.rows() if isinstance(r, EventRow)]
        self.assertEqual(row.text(), "◆  15:00   Dentist")
        agenda.delete(row.entry)
        self.assertEqual(self.texts(), [NOTHING_ON])
        self.assertIn("Deleted “Dentist”", present(self.window._status).text())

    def test_events_from_elsewhere_show_at_once(self) -> None:
        self.book.calendar.add_event(MONDAY, "Market day")  # as a sync would
        self.assertIn("◆  All day   Market day", self.texts())
        self.assertEqual(self.cell(MONDAY).text(), "7\n◆◆ ○1 ✎")

    def test_completing_a_duty_moves_it_to_done(self) -> None:
        bins = self.book.tasks.find("Put the bins out")[0].task
        self.book.tasks.log(bins.id)
        self.assertIn("✓  Put the bins out", self.texts())
        self.assertNotIn("○  Put the bins out", self.texts())

    def test_the_arrows_turn_the_months_and_today_comes_back(self) -> None:
        self.panel.forward.click()
        self.assertEqual(self.panel.title.text(), "January 2027")
        self.assertEqual(self.panel.picked, date(2027, 1, 1))
        self.panel.back.click()
        self.assertEqual(self.panel.picked, MONDAY, "today's month: back on today")
        self.panel.back.click()
        self.assertEqual(self.panel.title.text(), "November 2026")
        self.panel.today_button.click()
        self.assertEqual(self.panel.picked, MONDAY)

    def test_the_journal_link_opens_the_journal_on_that_day(self) -> None:
        journal = present(self.window.panels).journal
        journal.show_day(date(2026, 12, 1))
        (link,) = [r for r in self.panel.agenda.rows() if isinstance(r, QPushButton)]
        self.assertTrue(link.text().startswith("✎"))
        link.click()
        self.assertEqual(journal.day, MONDAY)

    def test_one_row_tall_it_shows_only_the_day_and_steps_by_days(self) -> None:
        self.window.set_unlocked(True)
        present(self.window.square_layout.arranger).choose_size("calendar", Size.WIDE)
        self.window.set_unlocked(False)
        self.assertTrue(self.panel.compact)
        self.assertFalse(self.panel.month.isVisibleTo(self.panel))
        self.assertEqual(self.panel.title.text(), "Mon 7 Dec")
        self.panel.forward.click()
        self.assertEqual(self.panel.picked, date(2026, 12, 8))
        self.assertEqual(self.texts(), [NOTHING_ON])


if __name__ == "__main__":
    unittest.main()
