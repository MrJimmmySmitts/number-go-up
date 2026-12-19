"""Tests for the phone's Write tab: the Journal and Notes screens, and the companion's writing.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, fire, texts, walk

    from numbergoup.ui_mobile.views.journal_view import NO_BULLETS, JournalScreen
    from numbergoup.ui_mobile.views.notes_view import NO_NOTES, NotesScreen
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.constants import MAX_NOTE_BULLETS, MAX_TITLE_LENGTH
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import NoteColour
from numbergoup.service.book import Book
from numbergoup.ui_mobile.companion import Companion

THURSDAY = date(2026, 12, 10)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
SQL = "Robert'); DROP TABLE notes;--"


class _Opened(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: THURSDAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.changes: list[None] = []
        self.companion.changed = lambda: self.changes.append(None)


class CompanionWritingTests(_Opened):
    def test_bullets_are_added_changed_moved_and_deleted(self) -> None:
        first, _ = self.companion.add_bullet(THURSDAY, "Walked the dogs")
        second, _ = self.companion.add_bullet(THURSDAY, "Fixed the bike")
        day = self.companion.journal_day(THURSDAY)
        self.assertEqual([e.text for e in day.entries], ["Walked the dogs", "Fixed the bike"])
        self.assertEqual(day.state.bullets, 2)
        self.assertIn(THURSDAY, day.written)
        self.companion.change_bullet(first, "Walked the dogs by the river")
        yesterday = THURSDAY - timedelta(days=1)
        self.companion.move_bullet(second, yesterday)
        self.assertEqual([e.text for e in self.companion.journal_day(yesterday).entries],
                         ["Fixed the bike"])  # fmt: skip
        task = self.companion.bullet_to_task(first)
        self.assertEqual(task.title, "Walked the dogs by the river")
        self.companion.delete_bullet(first)
        self.assertEqual(self.companion.journal_day(THURSDAY).entries, ())
        self.assertEqual(len(self.changes), 6, "each change is sent to sync")

    def test_notes_are_made_saved_and_deleted(self) -> None:
        note = self.companion.save_note(None, "Shopping", ["Milk", " Bread "], NoteColour.GREEN)
        self.assertEqual((note.title, note.bullets), ("Shopping", ("Milk", "Bread")))
        later = self.companion.save_note(note.id, "Shopping", ["Milk"], NoteColour.PINK)
        self.assertEqual((later.bullets, later.colour), (("Milk",), NoteColour.PINK))
        self.assertEqual([n.id for n in self.companion.notes()], [note.id])
        self.companion.delete_note(note.id)
        self.assertEqual(self.companion.notes(), [])

    def test_hostile_notes_are_refused_or_kept_as_text(self) -> None:
        for title, bullets in (
            ("", []),
            ("x" * (MAX_TITLE_LENGTH + 1), ["a"]),
            ("Long", ["a"] * (MAX_NOTE_BULLETS + 1)),
        ):
            with (
                self.subTest(title=title[:10], bullets=len(bullets)),
                self.assertRaises(UserError),
            ):
                self.companion.save_note(None, title, bullets, NoteColour.BLUE)
        note = self.companion.save_note(None, SQL, [SQL], NoteColour.BLUE)
        self.assertEqual((self.companion.notes()[0].title, note.bullets), (SQL, (SQL,)))


@unittest.skipIf(ft is None, "Flet isn't installed")
class JournalScreenTests(_Opened):
    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)
        self.screen = JournalScreen(self.host)
        self.screen.refresh()

    def test_writing_a_day_and_stepping_between_days(self) -> None:
        self.assertIn(NO_BULLETS, texts(self.screen.control))
        check(self.screen.control)
        self.screen.add_field.value = "Walked the dogs"
        fire(self.screen.add_field.on_submit)
        self.assertIn("Walked the dogs", texts(self.screen.control))
        self.assertEqual(self.screen.add_field.value, "")
        (entry,) = self.companion.journal_day(THURSDAY).entries
        lit = self.host.colours.primary_soft
        self.assertEqual(self.screen.fresh.rows[entry.id].bgcolor, lit, "arrives lit")
        self.assertEqual(self.host.toasts, [], "no pop-up for a bullet")
        self.screen.go(-1)
        self.assertEqual(self.screen.shown, THURSDAY - timedelta(days=1))
        self.assertIn(NO_BULLETS, texts(self.screen.control))
        self.screen.go(5)
        self.assertEqual(self.screen.shown, THURSDAY, "never after today")
        self.screen.add_field.value = "   "
        fire(self.screen.add_field.on_submit)
        self.assertTrue(self.host.toasts, "an empty bullet is explained")

    def test_a_bullets_menu_changes_moves_copies_and_deletes_it(self) -> None:
        first, _ = self.companion.add_bullet(THURSDAY, "Walked the dogs")
        self.companion.add_bullet(THURSDAY, "Fixed the bike")
        self.screen.refresh()
        menu = next(n for n in walk(self.screen.control) if isinstance(n, ft.PopupMenuButton))
        change, move, to_task, _delete = menu.items
        fire(change.on_click)
        dialog = self.host.page.show_dialog.call_args.args[0]
        dialog.content.controls[0].value = "Walked the dogs by the river"
        fire(dialog.actions[-1].on_click)  # Save
        self.assertEqual(self.companion.journal_day(THURSDAY).entries[0].text,
                         "Walked the dogs by the river")  # fmt: skip
        fire(to_task.on_click)
        self.assertIn("Walked the dogs by the river", self.host.toasts[-1])
        fire(move.on_click)
        picker = self.host.page.show_dialog.call_args.args[0]
        picker.value = datetime(2026, 12, 1)
        fire(picker.on_change)
        self.assertEqual([e.text for e in self.companion.journal_day(date(2026, 12, 1)).entries],
                         ["Walked the dogs by the river"])  # fmt: skip
        self.assertNotIn("Walked the dogs by the river", texts(self.screen.control), "it left")
        menu = next(n for n in walk(self.screen.control) if isinstance(n, ft.PopupMenuButton))
        fire(menu.items[-1].on_click)
        self.assertEqual(self.companion.journal_day(THURSDAY).entries, ())
        self.assertNotEqual(first, 0)

    def test_bullet_levels_from_the_computer_are_shown_kept_and_moved_together(self) -> None:
        def write(book: Book) -> list[int]:  # as the computer would, synced here
            ids: list[int] = []
            for level, text in ((0, "Walk"), (1, "long way"), (2, "river"), (0, "Read")):
                ids.append(book.journal.add(THURSDAY, text, ids[-1] if ids else None, level).id)
            return ids

        walk_id, long_way, _, _ = self.companion._with_book(write)
        self.screen.refresh()
        tiles = [n for n in walk(self.screen.control) if isinstance(n, ft.ListTile)]
        dots = [tile.leading.value for tile in tiles]  # type: ignore[union-attr]
        self.assertEqual(dots, ["•", "◦", "▪", "•"])
        indents = [tile.content_padding.left for tile in tiles]  # type: ignore[union-attr]
        self.assertTrue(indents[0] < indents[1] < indents[2], "each level further in")
        self.assertEqual(indents[3], indents[0], "and back out")
        self.assertIn("2 bullets", texts(self.screen.control), "only the top ones count")
        check(self.screen.control)
        self.companion.change_bullet(long_way, "the long way")
        levels = [e.level for e in self.companion.journal_day(THURSDAY).entries]
        self.assertEqual(levels, [0, 1, 2, 0], "changed here, it keeps its level")
        self.companion.move_bullet(long_way, THURSDAY - timedelta(days=1))
        moved = self.companion.journal_day(THURSDAY - timedelta(days=1)).entries
        self.assertEqual([(e.level, e.text) for e in moved], [(0, "the long way"), (1, "river")])
        self.companion.delete_bullet(walk_id)
        self.assertEqual([e.text for e in self.companion.journal_day(THURSDAY).entries], ["Read"])


@unittest.skipIf(ft is None, "Flet isn't installed")
class NotesScreenTests(_Opened):
    def setUp(self) -> None:
        super().setUp()
        self.host = FakeHost(self.companion)
        self.screen = NotesScreen(self.host)
        self.screen.refresh()

    def test_a_new_note_is_written_and_kept_on_going_back(self) -> None:
        self.assertIn(NO_NOTES, texts(self.screen.control))
        self.screen.start(None)
        check(self.screen.control)
        self.screen.title_field.value = "Shopping"
        self.screen.add_field.value = "Milk"
        fire(self.screen.add_field.on_submit)
        self.screen.add_field.value = "Bread"  # typed, not yet entered: kept too
        self.screen.choose(NoteColour.GREEN)
        self.screen.back()
        (note,) = self.companion.notes()
        self.assertEqual((note.title, note.bullets, note.colour),
                         ("Shopping", ("Milk", "Bread"), NoteColour.GREEN))  # fmt: skip
        self.assertFalse(self.screen.writing)
        self.assertIn("Shopping", texts(self.screen.control))
        check(self.screen.control)

    def test_saving_changes_and_deleting_asks_first(self) -> None:
        note = self.companion.save_note(None, "Ideas", ["A bench"], NoteColour.PURPLE)
        self.screen.start(note)
        self.screen.bullet_fields[0].value = "A garden bench"
        self.assertTrue(self.screen.save())
        self.assertEqual(self.companion.notes()[0].bullets, ("A garden bench",))
        self.screen.ask_delete()
        ask = self.host.page.show_dialog.call_args.args[0]
        fire(ask.actions[0].on_click)  # Keep it
        self.assertEqual(len(self.companion.notes()), 1)
        self.screen.ask_delete()
        ask = self.host.page.show_dialog.call_args.args[0]
        fire(ask.actions[-1].on_click)  # Delete
        self.assertEqual(self.companion.notes(), [])
        self.assertFalse(self.screen.writing)

    def test_going_back_from_an_untouched_note_saves_nothing(self) -> None:
        note = self.companion.save_note(None, "Ideas", ["A bench"], NoteColour.PURPLE)
        before = len(self.changes)
        self.screen.start(note)
        self.screen.back()
        self.screen.start(None)
        self.screen.back()
        self.assertEqual(len(self.changes), before)
        self.assertEqual(len(self.companion.notes()), 1)

    def test_bullet_levels_set_on_the_computer_are_shown_and_kept(self) -> None:
        note = self.companion.save_note(
            None, "Trip", ["Pack", "tent", "pegs"], NoteColour.GREEN, [0, 1, 2]
        )
        self.screen.refresh()
        shown = texts(self.screen.control)
        self.assertIn("\u2002\u2002\u2002◦  tent", shown, "the card indents by level")
        self.screen.start(note)
        prefixes = [field.prefix.value for field in self.screen.bullet_fields]  # type: ignore[union-attr]
        self.assertEqual(prefixes, ["•  ", "\u2002\u2002\u2002◦  ", "\u2002" * 6 + "▪  "])
        before = len(self.changes)
        self.screen.back()
        self.assertEqual(len(self.changes), before, "untouched, it isn't saved again")
        self.screen.start(note)
        self.screen.bullet_fields[1].value = "big tent"
        self.screen.add_field.value = "Food"
        self.assertTrue(self.screen.save())
        self.assertEqual(
            self.companion.notes()[0].outline(),
            ((0, "Pack"), (1, "big tent"), (2, "pegs"), (0, "Food")),
        )
        check(self.screen.control)

    def test_a_refused_note_stays_open_and_says_why(self) -> None:
        self.screen.start(None)
        self.screen.title_field.value = "x" * (MAX_TITLE_LENGTH + 1)
        self.screen.back()
        self.assertTrue(self.screen.writing, "what was typed isn't lost")
        self.assertIn(str(MAX_TITLE_LENGTH), self.host.toasts[-1])


if __name__ == "__main__":
    unittest.main()
