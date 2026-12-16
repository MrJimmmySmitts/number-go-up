"""Tests for the phone's Calendar tab: Coming up, the month, the picked day, and its forms.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, fire, texts

    from numbergoup.ui_mobile.views.calendar_month import cell_dots, day_heading
    from numbergoup.ui_mobile.views.calendar_view import (
        COMING_UP,
        MONTH,
        NOTHING_COMING,
        CalendarScreen,
    )
    from numbergoup.ui_mobile.views.event_form import EventForm, NoteForm
    from numbergoup.ui_mobile.views.forms import NO_DAY, DayButton
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.calendar import CalendarDay
from numbergoup.domain.day_notes import DayNote
from numbergoup.domain.events import Event
from numbergoup.ui_mobile.companion import Companion

THURSDAY = date(2026, 12, 10)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


@unittest.skipIf(ft is None, "Flet isn't installed")
class CalendarTabTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: THURSDAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.host = FakeHost(self.companion)
        self.changes: list[None] = []
        self.companion.changed = lambda: self.changes.append(None)
        self.screen = CalendarScreen(self.host)
        self.screen.refresh()

    def shown(self) -> list[str]:
        return texts(self.screen.control)

    def test_coming_up_lists_the_next_days_and_opens_one(self) -> None:
        self.assertIn(NOTHING_COMING, self.shown())
        self.companion.add_event(THURSDAY, "Dentist", "14:30")
        self.companion.add_day_note(date(2026, 12, 11), "Bring the forms")
        self.companion.add_event(date(2027, 1, 30), "Too far ahead")
        self.screen.refresh()
        check(self.screen.control)
        shown = self.shown()
        for text in ("TODAY", "14:30", "Dentist", "TOMORROW", "Bring the forms"):
            self.assertIn(text, shown)
        self.assertNotIn("Too far ahead", shown)
        self.assertEqual(len(self.changes), 3, "each change asks for a sync")
        lines = [c for c in _containers(self.screen.control) if c.on_click is not None]
        event_line, note_line = lines
        self.assertIn("change or delete", str(event_line.tooltip))
        fire(event_line.on_click)
        self.assertEqual(self.screen.view, COMING_UP, "an event opens its form, not its day")
        dialog = self.host.page.show_dialog.call_args.args[0]
        self.assertIsInstance(dialog, ft.AlertDialog)
        self.assertIn("Change the event", texts(dialog))
        self.assertIn("Dentist", [getattr(c, "value", None) for c in dialog.content.controls])
        fire(note_line.on_click)
        self.assertEqual((self.screen.view, self.screen.picked), (MONTH, date(2026, 12, 11)))

    def test_the_month_picks_days_and_turns(self) -> None:
        self.companion.add_event(date(2026, 12, 24), "Market", "9:00")
        self.screen.show_view(MONTH)
        check(self.screen.control)
        self.assertIn("December 2026", self.shown())
        self.assertIn("Today  ·  Thursday 10 December", self.shown())
        cell = next(c for c in _containers(self.screen.control) if c.data == date(2026, 12, 24))
        fire(cell.on_click)
        self.assertIn("Thursday 24 December", self.shown())
        self.assertIn("Market", self.shown())
        self.screen.step(1)
        self.assertIn("January 2027", self.shown())
        self.assertEqual(self.screen.picked, date(2027, 1, 1))
        self.screen.step(-1)
        self.assertEqual(self.screen.picked, THURSDAY, "this month: today")
        self.screen.step(-1)
        self.screen.go_today()
        self.assertEqual(self.screen.picked, THURSDAY)
        self.screen.show_view("anything else")
        self.assertIn(NOTHING_COMING, self.shown())

    def test_notes_on_the_picked_day(self) -> None:
        self.screen.open_day(date(2026, 12, 12))
        self.screen.day.note_field.value = "Book the vet"
        fire(self.screen.day.note_field.on_submit)
        self.assertEqual([n.text for n in self.companion.calendar_day(date(2026, 12, 12)).notes],
                         ["Book the vet"])  # fmt: skip
        self.assertEqual(self.screen.day.note_field.value, "")
        self.screen.add_note("   ")
        self.assertTrue(self.host.toasts, "an empty note is refused")
        (note,) = self.companion.calendar_day(date(2026, 12, 12)).notes
        form = NoteForm(self.host, note, self.screen.refresh)
        form.text.value = "Book the vet for Rex"
        form.form.save()
        self.assertEqual(self.companion.calendar_day(date(2026, 12, 12)).notes[0].text,
                         "Book the vet for Rex")  # fmt: skip
        form = NoteForm(self.host, self.companion.calendar_day(date(2026, 12, 12)).notes[0],
                        self.screen.refresh)  # fmt: skip
        form.form.delete()
        self.assertEqual(self.companion.calendar_day(date(2026, 12, 12)).notes, ())
        self.assertEqual(self.host.toasts[-1], "A note can't be empty.", "no pop-up on deleting")

    def test_adding_changing_and_deleting_an_event(self) -> None:
        self.screen.open_day(date(2026, 12, 18))
        self.screen.open_event(None)
        self.host.page.show_dialog.assert_called()
        form = EventForm(self.host, date(2026, 12, 18), self.screen.refresh)
        self.assertEqual(form.day.day, date(2026, 12, 18))
        form.title.value = "Carols"
        form.time.value = "7pm"
        form.form.save()
        self.assertFalse(form.form.dialog.open, "closed once saved")
        self.assertEqual(self.host.toasts, [], "the event arrives lit instead of a pop-up")
        (event,) = self.companion.calendar_day(date(2026, 12, 18)).events
        self.assertEqual(event.time, "19:00")
        self.assertIn("Carols", self.shown())

        change = EventForm(self.host, THURSDAY, self.screen.refresh, event)
        change.title.value = ""
        change.form.save()
        self.assertTrue(self.host.toasts[-1], "an empty title is refused")
        change.title.value = "Carol singing"
        change.day.picked(datetime(2026, 12, 19, 0, 0))
        change.form.save()
        self.assertEqual([e.title for e in self.companion.calendar_day(date(2026, 12, 19)).events],
                         ["Carol singing"])  # fmt: skip
        moved = self.companion.calendar_day(date(2026, 12, 19)).events[0]
        EventForm(self.host, THURSDAY, self.screen.refresh, moved).form.delete()
        self.assertEqual(self.companion.calendar_day(date(2026, 12, 19)).events, ())
        self.assertEqual(len(self.host.toasts), 1, "only the refusal: deleting has no pop-up")

    def test_a_day_button_picks_or_clears_a_day(self) -> None:
        button = DayButton(self.host, None, optional=True)
        self.assertEqual(button.button.content, NO_DAY)
        button.pick()
        picker = self.host.page.show_dialog.call_args.args[0]
        self.assertEqual(picker.value, THURSDAY, "starts on the profile's today")
        picker.value = date(2027, 3, 31)
        fire(picker.on_change)
        self.assertEqual((button.day, button.button.content), (date(2027, 3, 31), "Wed 31 Mar"))
        button.picked(None)  # cancelled: kept
        self.assertEqual(button.day, date(2027, 3, 31))
        fire(button.clear_button.on_click)
        self.assertIsNone(button.day)

    def test_dots_and_headings(self) -> None:
        event = Event(1, THURSDAY, "", "x")
        note = DayNote(1, THURSDAY, "y", 1)
        self.assertEqual(cell_dots(CalendarDay(THURSDAY)), "")
        self.assertEqual(cell_dots(CalendarDay(THURSDAY, events=(event,) * 5)), "●●●")
        self.assertEqual(cell_dots(CalendarDay(THURSDAY, events=(event,), notes=(note,))), "●•")
        self.assertEqual(
            day_heading(date(2026, 12, 11), THURSDAY), "Tomorrow  ·  Friday 11 December"
        )
        self.assertEqual(day_heading(date(2026, 12, 20), THURSDAY), "Sunday 20 December")

    def test_the_picked_day_shows_its_routine(self) -> None:
        task = self.companion.today().daily[0]
        self.companion.complete(task.task_id)
        self.companion.add_journal("A good day")
        self.screen.show_view(MONTH)
        day = self.companion.calendar_day(THURSDAY)
        shown = self.shown()
        self.assertIn(f"✓  {task.title}", shown)
        self.assertIn("✎  1 journal bullet", shown)
        for title in day.due:
            self.assertIn(f"○  {title}", shown)


def _containers(control: object) -> list[ft.Container]:
    from phone_fakes import walk

    return [node for node in walk(control) if isinstance(node, ft.Container)]


if __name__ == "__main__":
    unittest.main()
