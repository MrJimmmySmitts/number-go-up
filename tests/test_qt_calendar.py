"""Tests for the calendar (Qt), run offscreen: the panel's Coming up, adding, and the full page."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from checks import present, unlock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton
    from qt_fakes import qt_app

    from numbergoup.ui_qt.calendar.agenda import NO_EVENTS, EventRow
    from numbergoup.ui_qt.calendar.event_dialog import DELETE_AGAIN, EventDialog
    from numbergoup.ui_qt.calendar.event_edit import EDIT
    from numbergoup.ui_qt.calendar.page import CalendarPage
    from numbergoup.ui_qt.calendar.panel import SMALL_LINES, CalendarPanel
    from numbergoup.ui_qt.calendar.upcoming import NOTHING_COMING
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

CHEAP = ScryptCost(n=2**10)
MONDAY = date(2026, 12, 7)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class CalendarTests(unittest.TestCase):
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
        self.addCleanup(unlock(self.book))
        self.book.tasks.add("Put the bins out", Rarity.COMMON, [next(iter(Skill))], weekdays=1)
        self.book.calendar.add_event(MONDAY, "Dentist", "2:30pm")
        self.book.calendar.add_note(date(2026, 12, 9), "Book the vet")
        self.book.journal.add(MONDAY, "Walked to the market")
        self.window = MainWindow(self.book)
        if self.window.survey_open:
            self.window.close_survey()
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)
        self.panel: CalendarPanel = present(self.window.panels).calendar
        self.panel.fit_to(short=False, narrow=False)  # as if square, whatever the layout
        self.page: CalendarPage = present(self.window.pages).calendar

    def opening(self) -> list[EventDialog]:
        """Catch each event window opened (instead of showing it), in a list."""
        opened: list[EventDialog] = []

        def caught(dialog: EventDialog) -> int:
            opened.append(dialog)
            self.addCleanup(dialog.close)
            return 0

        patcher = mock.patch.object(EventDialog, "exec", new=caught)
        patcher.start()
        self.addCleanup(patcher.stop)
        return opened

    def menus(self) -> list[list[str]]:
        """Catch each right-click menu (instead of showing it), as its labels."""
        shown: list[list[str]] = []

        class CaughtMenu(QMenu):
            def exec(self, *_args: object) -> None:  # type: ignore[override]
                shown.append([action.text() for action in self.actions()])

        patcher = mock.patch("numbergoup.ui_qt.calendar.event_edit.QMenu", CaughtMenu)
        patcher.start()
        self.addCleanup(patcher.stop)
        return shown

    def status(self) -> str:
        return present(self.window._status).text()

    def coming_up(self) -> list[str]:
        return [line.text() for line in self.panel.upcoming.lines]

    def headings(self) -> list[str]:
        return [heading.text() for heading in self.panel.upcoming.headings]

    def agenda(self) -> list[str]:
        return [row.text() for row in self.page.agenda.rows()]  # type: ignore[attr-defined]

    def notes(self) -> list[str]:
        return [row.text() for row in self.page.agenda.notes.rows()]

    # ----- the panel -----

    def test_the_panel_lists_whats_coming_up_by_day(self) -> None:
        self.assertEqual(self.headings(), ["TODAY", "WED 9 DEC"])
        self.assertEqual(self.coming_up(), ["14:30  Dentist", "•  Book the vet"])

    def test_nothing_coming_up(self) -> None:
        for day in self.book.calendar.upcoming():
            for event in day.events:
                self.book.calendar.delete_event(event.id)
            for note in day.notes:
                self.book.calendar.delete_note(note.id)
        self.assertEqual((self.coming_up(), self.headings()), ([], []))
        labels = present(self.panel.upcoming.widget()).findChildren(QLabel)
        self.assertIn(NOTHING_COMING, [label.text() for label in labels])

    def test_small_it_shows_only_the_first_lines(self) -> None:
        for hour in range(9, 15):
            self.book.calendar.add_event(MONDAY, f"Meeting {hour}", f"{hour}")
        self.panel.fit_to(short=True, narrow=False)
        self.assertEqual(len(self.panel.upcoming.lines), 8, "wide: it scrolls")
        self.panel.fit_to(short=True, narrow=True)
        self.assertEqual(len(self.panel.upcoming.lines), SMALL_LINES)
        self.assertFalse(self.panel.heading.isVisibleTo(self.panel))
        self.assertEqual(self.panel.full_button.text(), "Month")
        self.panel.fit_to(short=False, narrow=False)
        self.assertEqual(len(self.panel.upcoming.lines), 8)

    def test_quick_add_puts_an_event_on_the_day_picked(self) -> None:
        dialog = EventDialog(self.panel.host, MONDAY)
        self.addCleanup(dialog.close)
        self.assertIn("Monday 7 December 2026", dialog.day_button.text())
        dialog.day = date(2026, 12, 11)
        QTest.keyClicks(dialog.title_field, "Guild meeting")
        QTest.keyClicks(dialog.time_field, "7pm")
        dialog.save()
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertIn("FRI 11 DEC", self.headings())
        self.assertIn("19:00  Guild meeting", self.coming_up())
        self.assertIn("Added “Guild meeting”", self.status())

    def test_quick_add_keeps_what_was_typed_when_refused(self) -> None:
        dialog = EventDialog(self.panel.host, MONDAY)
        self.addCleanup(dialog.close)
        dialog.save()  # nothing typed: nothing added, still open
        self.assertNotEqual(dialog.result(), dialog.DialogCode.Accepted)
        dialog.title_field.setText("Lunch")
        dialog.time_field.setText("25:00")
        dialog.save()
        self.assertIn("Write the time", self.status())
        self.assertEqual((dialog.title_field.text(), dialog.time_field.text()), ("Lunch", "25:00"))
        self.assertEqual(len(self.book.calendar.on(MONDAY).events), 1)

    def test_changing_an_event_in_its_window(self) -> None:
        (event,) = self.book.calendar.on(MONDAY).events
        dialog = EventDialog(self.panel.host, date(2026, 12, 20), event)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.windowTitle(), "Change event")
        self.assertEqual((dialog.title_field.text(), dialog.time_field.text()),
                         ("Dentist", "14:30"))  # fmt: skip
        self.assertIn("Monday 7 December 2026", dialog.day_button.text(), "the event's day")
        self.assertEqual(dialog.save_button.text(), "Save")
        dialog.title_field.setText("Dentist (check-up)")
        dialog.time_field.setText("")
        dialog.day = date(2026, 12, 10)
        dialog.save()
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(self.book.calendar.on(MONDAY).events, ())
        (moved,) = self.book.calendar.on(date(2026, 12, 10)).events
        self.assertEqual((moved.id, moved.title, moved.time), (event.id, "Dentist (check-up)", ""))
        self.assertIn("All day  Dentist (check-up)", self.coming_up())
        self.assertIn("Changed “Dentist (check-up)”", self.status())

    def test_a_refused_change_keeps_the_window_open(self) -> None:
        (event,) = self.book.calendar.on(MONDAY).events
        dialog = EventDialog(self.panel.host, MONDAY, event)
        self.addCleanup(dialog.close)
        dialog.time_field.setText("25:00")
        dialog.save()
        self.assertNotEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertIn("Write the time", self.status())
        self.assertEqual(self.book.calendar.on(MONDAY).events[0].time, "14:30")

    def test_deleting_from_the_window_asks_for_a_second_press(self) -> None:
        (event,) = self.book.calendar.on(MONDAY).events
        dialog = EventDialog(self.panel.host, MONDAY, event)
        self.addCleanup(dialog.close)
        self.assertFalse(dialog.delete_button.isHidden())
        dialog.delete_button.click()
        self.assertEqual(dialog.delete_button.text(), DELETE_AGAIN)
        self.assertEqual(len(self.book.calendar.on(MONDAY).events), 1, "not yet")
        dialog.delete_button.click()
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(self.book.calendar.on(MONDAY).events, ())
        self.assertIn("Deleted “Dentist”", self.status())
        self.assertTrue(EventDialog(self.panel.host, MONDAY).delete_button.isHidden(),
                        "nothing to delete when adding")  # fmt: skip

    def test_clicking_an_event_in_coming_up_opens_it(self) -> None:
        opened = self.opening()
        line = self.panel.upcoming.lines[0]
        self.assertEqual(line.text(), "14:30  Dentist")
        self.assertIn("change or delete", line.toolTip())
        QTest.mouseClick(line, Qt.MouseButton.LeftButton)
        (dialog,) = opened
        self.assertEqual(present(dialog.entry).title, "Dentist")
        self.assertFalse(self.window.calendar_open, "it stays in the Town Square")

    def test_right_clicking_an_event_in_coming_up_offers_a_menu(self) -> None:
        shown = self.menus()
        line = self.panel.upcoming.lines[0]
        line.customContextMenuRequested.emit(QPoint(4, 4))
        self.assertEqual(shown, [[EDIT, "Delete"]])
        self.panel.upcoming.lines[1].customContextMenuRequested.emit(QPoint(4, 4))
        self.assertEqual(len(shown), 1, "a note has no event menu")

    def test_the_mini_windows_calendar_opens_events_too(self) -> None:
        from numbergoup.ui_qt.windows.mini_tabs import CALENDAR

        opened = self.opening()
        self.window.open_mini()
        mini = present(self.window.mini)
        mini.tabs.buttons[CALENDAR].click()
        self.app.processEvents()
        panel = mini.stack.currentWidget()
        self.assertIsInstance(panel, CalendarPanel)
        assert isinstance(panel, CalendarPanel)
        QTest.mouseClick(panel.upcoming.lines[0], Qt.MouseButton.LeftButton)
        (dialog,) = opened
        self.assertEqual(present(dialog.entry).title, "Dentist")
        dialog.title_field.setText("Dentist at 3")
        dialog.save()
        self.assertEqual(self.book.calendar.on(MONDAY).events[0].title, "Dentist at 3")

    # ----- going to the full calendar and back -----

    def test_full_calendar_opens_on_today_and_esc_goes_back(self) -> None:
        self.panel.full_button.click()
        self.assertTrue(self.window.calendar_open)
        self.assertEqual(self.page.picked, MONDAY)
        self.assertEqual(self.page.title.text(), "December 2026")
        QTest.keyClick(self.page, Qt.Key.Key_Escape)
        self.assertFalse(self.window.calendar_open)

    def test_clicking_a_line_opens_its_day(self) -> None:
        line = self.panel.upcoming.lines[1]
        QTest.mouseClick(line, Qt.MouseButton.LeftButton)
        self.assertTrue(self.window.calendar_open)
        self.assertEqual(self.page.picked, date(2026, 12, 9))
        self.assertEqual(self.notes(), ["•  Book the vet"])
        self.page.back.click()
        self.assertFalse(self.window.calendar_open)

    # ----- the full calendar -----

    def open_on(self, day: date) -> None:
        self.window.open_calendar(day)

    def test_the_month_shows_each_days_events_notes_and_marks(self) -> None:
        self.open_on(MONDAY)
        cell = present(self.page.board.cell(MONDAY))
        self.assertEqual(cell.texts(), ["14:30 Dentist"])
        self.assertEqual(cell.marks.text(), "○1 ✎")
        self.assertTrue(cell.property("today") and cell.property("picked"))
        self.assertEqual(
            present(self.page.board.cell(date(2026, 12, 9))).texts(), ["• Book the vet"]
        )
        self.assertTrue(present(self.page.board.cell(date(2026, 11, 30))).property("other"))

    def test_a_busy_day_says_how_many_more(self) -> None:
        for hour in range(9, 14):
            self.book.calendar.add_event(MONDAY, f"Meeting {hour}", f"{hour}")
        self.open_on(MONDAY)
        cell = present(self.page.board.cell(MONDAY))
        self.assertEqual(cell.texts()[-1], "+3 more")
        self.assertEqual(len(cell.texts()), 4)

    def test_picking_a_day_shows_it_whole(self) -> None:
        self.open_on(MONDAY)
        self.assertEqual(self.page.agenda.heading.text(), "Monday 7 December 2026")
        self.assertEqual(self.page.agenda.when.text(), "TODAY")
        self.assertEqual(self.agenda()[0], "14:30  Dentist")
        self.assertIn("○  Put the bins out", self.agenda())
        QTest.mouseClick(
            present(self.page.board.cell(date(2026, 12, 8))), Qt.MouseButton.LeftButton
        )
        self.assertEqual(self.page.picked, date(2026, 12, 8))
        self.assertEqual(self.agenda(), [NO_EVENTS])
        self.assertFalse(self.page.agenda.routine_heading.isVisibleTo(self.page))

    def test_adding_an_event_on_the_day(self) -> None:
        self.open_on(date(2026, 12, 10))
        agenda = self.page.agenda
        QTest.keyClicks(agenda.time_field, "7pm")
        QTest.keyClicks(agenda.title_field, "Guild meeting")
        QTest.keyClick(agenda.title_field, Qt.Key.Key_Return)
        self.assertEqual(self.agenda(), ["19:00  Guild meeting"])
        self.assertEqual((agenda.time_field.text(), agenda.title_field.text()), ("", ""))
        self.assertEqual(present(self.page.board.cell(date(2026, 12, 10))).texts(),
                         ["19:00 Guild meeting"])  # fmt: skip
        self.assertIn("19:00  Guild meeting", self.coming_up(), "the panel follows")

    def test_changing_and_deleting_an_event(self) -> None:
        self.open_on(MONDAY)
        agenda = self.page.agenda
        row = next(r for r in agenda.rows() if isinstance(r, EventRow))
        agenda.change(row.entry, day=date(2026, 12, 9), title="Dentist", time="15:00")
        self.assertEqual(self.agenda()[0], NO_EVENTS, "gone from Monday")
        self.page.pick(date(2026, 12, 9))
        (row,) = [r for r in agenda.rows() if isinstance(r, EventRow)]
        self.assertEqual(row.text(), "15:00  Dentist")
        agenda.delete(row.entry)
        self.assertEqual(self.agenda(), [NO_EVENTS])
        self.assertIn("Deleted “Dentist”", self.status())

    def test_clicking_an_event_on_the_picked_day_opens_it(self) -> None:
        opened = self.opening()
        self.open_on(MONDAY)
        row = next(r for r in self.page.agenda.rows() if isinstance(r, EventRow))
        self.assertIn("change or delete", row.toolTip())
        QTest.mouseClick(row, Qt.MouseButton.LeftButton)
        (dialog,) = opened
        self.assertEqual(present(dialog.entry).id, row.entry.id)

    def test_the_picked_days_menu_opens_first_and_deletes_last(self) -> None:
        shown = self.menus()
        self.open_on(MONDAY)
        row = next(r for r in self.page.agenda.rows() if isinstance(r, EventRow))
        row.customContextMenuRequested.emit(QPoint(4, 4))
        self.assertEqual(shown, [[EDIT, "Rename…", "Change the time…",
                                  "Move to another day…", "Delete"]])  # fmt: skip

    def test_clicking_an_event_in_the_month_opens_it(self) -> None:
        opened = self.opening()
        self.open_on(date(2026, 12, 9))
        cell = present(self.page.board.cell(MONDAY))
        line = cell.lines[0]
        self.assertIn("change or delete", line.toolTip())
        QTest.mouseClick(cell, Qt.MouseButton.LeftButton, pos=line.geometry().center())
        self.assertEqual(self.page.picked, MONDAY, "the day is picked too")
        (dialog,) = opened
        self.assertEqual(present(dialog.entry).title, "Dentist")
        QTest.mouseClick(
            present(self.page.board.cell(date(2026, 12, 9))), Qt.MouseButton.LeftButton,
            pos=QPoint(4, 4),
        )  # fmt: skip
        self.assertEqual(self.page.picked, date(2026, 12, 9))
        self.assertEqual(len(opened), 1, "a click off an event only picks the day")

    def test_right_clicking_an_event_in_the_month_offers_the_days_menu(self) -> None:
        shown = self.menus()
        self.open_on(MONDAY)
        cell = present(self.page.board.cell(MONDAY))
        cell.customContextMenuRequested.emit(cell.lines[0].geometry().center())
        self.assertEqual(shown[0][0], EDIT)
        self.assertEqual(shown[0][-1], "Delete")
        cell.customContextMenuRequested.emit(QPoint(1, 1))
        self.assertEqual(len(shown), 1, "off an event, no menu")

    def test_writing_changing_and_deleting_notes(self) -> None:
        self.open_on(date(2026, 12, 9))
        notes = self.page.agenda.notes
        QTest.keyClicks(notes.field, "Bring the forms")
        QTest.keyClick(notes.field, Qt.Key.Key_Return)
        self.assertEqual(self.notes(), ["•  Book the vet", "•  Bring the forms"])
        self.assertEqual(notes.field.text(), "", "ready for the next")
        QTest.keyClick(notes.field, Qt.Key.Key_Return)  # nothing typed: nothing added
        self.assertEqual(len(self.notes()), 2)
        first = notes.rows()[0].note
        self.book.calendar.change_note(first.id, "Book the vet for Tuesday")  # as the dialog would
        self.assertEqual(self.notes()[0], "•  Book the vet for Tuesday")
        notes.delete(notes.rows()[0].note)
        self.assertEqual(self.notes(), ["•  Bring the forms"])
        self.assertIn("Deleted the note", self.status())
        self.assertNotIn(
            "Bring the forms", [e.text for e in self.book.journal.entries_on(date(2026, 12, 9))]
        )

    def test_the_arrows_turn_the_months_and_today_comes_back(self) -> None:
        self.open_on(MONDAY)
        self.page.later.click()
        self.assertEqual(self.page.title.text(), "January 2027")
        self.assertEqual(self.page.picked, date(2027, 1, 1))
        self.page.earlier.click()
        self.assertEqual(self.page.picked, MONDAY, "today's month: back on today")
        self.page.earlier.click()
        self.assertEqual(self.page.title.text(), "November 2026")
        self.page.today_button.click()
        self.assertEqual(self.page.picked, MONDAY)

    def test_completing_a_duty_moves_it_to_done(self) -> None:
        self.open_on(MONDAY)
        bins = self.book.tasks.find("Put the bins out")[0].task
        self.book.tasks.log(bins.id)
        self.assertIn("✓  Put the bins out", self.agenda())
        self.assertNotIn("○  Put the bins out", self.agenda())

    def test_the_journal_link_goes_back_to_the_journal_on_that_day(self) -> None:
        journal = present(self.window.panels).journal
        journal.show_day(date(2026, 12, 1))
        self.open_on(MONDAY)
        (link,) = [r for r in self.page.agenda.rows() if isinstance(r, QPushButton)]
        self.assertTrue(link.text().startswith("✎"))
        link.click()
        self.assertFalse(self.window.calendar_open)
        self.assertEqual(journal.day, MONDAY)


if __name__ == "__main__":
    unittest.main()
