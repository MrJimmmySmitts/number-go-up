"""Tests for the phone's Adventurer's Board: its Daily / Weekly / Challenges views.

The board's data and the companion's actions need no Flet; the Town Square's
board is drawn on a stand-in page (see ``phone_fakes``).
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, find, fire, texts, walk
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import weekday_bit
from numbergoup.domain.settings import is_shared
from numbergoup.domain.skills import DEFAULT_SKILL
from numbergoup.service.book import Book
from numbergoup.square.stored import BOARD_VIEWS
from numbergoup.ui_mobile.board import (
    CHALLENGES,
    DAILY,
    VIEW_SETTING,
    WEEKLY,
    duty_marks,
    view_or_daily,
)
from numbergoup.ui_mobile.companion import Companion

TODAY = date(2026, 12, 3)  # a Thursday
MONDAY = TODAY - timedelta(days=3)
SATURDAY = TODAY + timedelta(days=2)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
EXTRAS = ("Climb a hill", "Bake bread", "Paint a fence", "Read a chapter", "Write a letter")
"""Tasks that aren't daily, so there are challenges to deal."""


class BoardTestCase(unittest.TestCase):
    """A profile made on the phone, with challenges to deal and duties on three days."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)  # made on the phone: it gets the starters
        self.profile_id = self.companion.profiles()[0].id
        with self.on_the_computer() as book:
            for title in EXTRAS:
                task = book.tasks.add(title, Rarity.RARE, (DEFAULT_SKILL,))
                book.tasks.set_starred(task.id, False)
            for title, day in (("Bins out", MONDAY), ("Water plants", TODAY), ("Mow", SATURDAY)):
                book.tasks.add(title, Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(day))
        self.changes = 0

        def changed() -> None:
            self.changes += 1

        self.companion.changed = changed

    def on_the_computer(self) -> _Computer:
        """Close the profile on the phone and open it as the desktop does, until the block ends."""
        return _Computer(self)


class _Computer:
    def __init__(self, case: BoardTestCase) -> None:
        self.case = case

    def __enter__(self) -> Book:
        self.case.companion.lock()
        store = self.case.companion.store
        self.book = Book(store.unlock(self.case.profile_id, PASSWORD), clock=lambda: TODAY)
        return self.book

    def __exit__(self, *_exc: object) -> None:
        self.book.close()
        self.case.companion.unlock(self.case.profile_id, PASSWORD)


class DutyMarksTests(unittest.TestCase):
    def test_marked_as_on_the_desktop(self) -> None:
        self.assertEqual(duty_marks(TODAY, TODAY), ("TODAY", ""))
        self.assertEqual(duty_marks(SATURDAY, TODAY), ("SAT", "is due Saturday"))
        self.assertEqual(duty_marks(MONDAY, TODAY), ("MISSED MON", "was due Monday"))

    def test_a_stored_view_is_checked(self) -> None:
        for view in BOARD_VIEWS:
            self.assertEqual(view_or_daily(view), view)
        for hostile in (None, 3, "", "weekly'; DROP TABLE tasks;--", ["daily"], "x" * 10_000):
            with self.subTest(hostile=hostile):
                self.assertEqual(view_or_daily(hostile), DAILY)


class CompanionBoardTests(BoardTestCase):
    def test_the_week_waiting_and_marked(self) -> None:
        board = self.companion.board()
        self.assertTrue(board.any_duties)
        marks = [(d.task.title, d.badge) for d in board.week]
        self.assertEqual(
            marks, [("Water plants", "TODAY"), ("Mow", "SAT"), ("Bins out", "MISSED MON")]
        )
        water = board.week[0].task
        self.companion.complete(water.task_id)
        titles = [d.task.title for d in self.companion.board().week]
        self.assertNotIn("Water plants", titles, "a duty done leaves the week")
        self.assertIn("Water plants", [i.title for i in self.companion.today().done])

    def test_challenges_are_the_computers_and_a_new_set_syncs(self) -> None:
        dealt = [i.title for i in self.companion.board().challenges]
        self.assertTrue(dealt)
        self.assertLessEqual(set(dealt), set(EXTRAS), "never a daily task or a duty")
        with self.on_the_computer() as book:
            self.assertEqual([s.task.title for s in book.challenges.today()], dealt)
        self.changes = 0
        self.companion.new_challenges()
        self.assertEqual(self.changes, 1, "the reroll is shared, so it syncs")
        with self.on_the_computer() as book:
            again = [s.task.title for s in book.challenges.today()]
        self.assertEqual([i.title for i in self.companion.board().challenges], again)

    def test_a_challenge_done_moves_to_done_today_once(self) -> None:
        challenge = self.companion.board().challenges[0]
        self.companion.complete(challenge.task_id)
        self.assertNotIn(challenge.task_id, [i.task_id for i in self.companion.board().challenges])
        done = [i.task_id for i in self.companion.today().done]
        self.assertEqual(done.count(challenge.task_id), 1)

    def test_the_view_is_the_phones_own(self) -> None:
        self.assertEqual(self.companion.board_view(), DAILY, "at first")
        self.companion.set_board_view(WEEKLY)
        self.assertEqual(self.companion.board_view(), WEEKLY)
        self.assertFalse(is_shared(VIEW_SETTING), "the desktop's boards keep their own")
        self.assertEqual(self.changes, 0, "nothing to sync")
        self.companion.set_board_view("nonsense")
        self.assertEqual(self.companion.board_view(), DAILY)
        with self.on_the_computer() as book:
            book.set_setting(VIEW_SETTING, {"view": "challenges"})  # damaged
        self.assertEqual(self.companion.board_view(), DAILY)


@unittest.skipIf(ft is None, "Flet isn't installed")
class BoardScreenTests(BoardTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        self.host = FakeHost(self.companion)
        self.square = TownSquareScreen(self.host)
        self.square.refresh()

    def choose(self, view: str) -> None:
        switch = find(self.square.control, ft.SegmentedButton)
        switch.selected = [view]
        fire(switch.on_change)

    def test_the_switch_starts_on_daily_and_remembers(self) -> None:
        switch = find(self.square.control, ft.SegmentedButton)
        self.assertEqual(switch.selected, [DAILY])
        labels = [segment.label for segment in switch.segments]
        self.assertEqual(labels, ["Daily", "Weekly", "Challenges"])
        self.assertIn("Daily", texts(self.square.control))
        self.choose(CHALLENGES)
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        again = TownSquareScreen(self.host)
        again.refresh()
        self.assertEqual(find(again.control, ft.SegmentedButton).selected, [CHALLENGES])

    def test_weekly_holds_only_todays(self) -> None:
        self.choose(WEEKLY)
        shown = texts(self.square.control)
        for badge in ("TODAY", "SAT", "MISSED MON"):
            self.assertIn(badge, shown)
        held = [n for n in walk(self.square.control) if isinstance(n, ft.GestureDetector)]
        self.assertEqual(len(held), 1, "only today's duty is held")
        waiting = [
            n for n in walk(self.square.control) if isinstance(n, ft.Container) and n.on_click
        ]
        self.assertEqual(len(waiting), 2)
        fire(waiting[0].on_click)
        self.assertEqual(self.host.toasts[-1], "Mow is due Saturday.")
        check(self.square.control)

    def test_weekly_with_nothing_waiting_or_no_duties(self) -> None:
        from numbergoup.ui_mobile.views.board_view import ALL_DONE_DUTIES, NO_DUTIES

        self.choose(WEEKLY)
        with self.on_the_computer() as book:
            for duty in book.tasks.weekly_duties():
                book.tasks.set_schedule(duty.task.id, weekday_bit(TODAY))
            for duty in book.tasks.weekly_duties():
                book.tasks.log(duty.task.id)
        self.square.refresh()
        self.assertIn(ALL_DONE_DUTIES, texts(self.square.control))
        with self.on_the_computer() as book:
            for duty in book.tasks.weekly_duties():
                book.tasks.delete(duty.task.id)
        self.square.refresh()
        self.assertIn(NO_DUTIES, texts(self.square.control))

    def test_challenges_held_and_a_new_set(self) -> None:
        from numbergoup.ui_mobile.views.board_view import NEW_SET, NO_CHALLENGES

        self.choose(CHALLENGES)
        shown = texts(self.square.control)
        for item in self.companion.board().challenges:
            self.assertIn(item.title, shown)
        check(self.square.control)
        new_set = find(self.square.control, ft.OutlinedButton)
        self.assertEqual(new_set.content, NEW_SET)
        fire(new_set.on_click)
        self.assertEqual(self.host.toasts[-1], "A new set of challenges.")
        for item in self.companion.board().challenges:
            self.square._complete(item)
        self.assertIn(NO_CHALLENGES, texts(self.square.control))
        self.assertIn("Done today", texts(self.square.control))


if __name__ == "__main__":
    unittest.main()
