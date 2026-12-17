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
from numbergoup.pocket.board import (
    CHALLENGES,
    DAILY,
    LISTS,
    QUEST,
    SIDE_SETTING,
    SIDES,
    VIEW_SETTING,
    WEEKLY,
    duty_marks,
    list_or_daily,
    side_or_quest,
    view_or_daily,
)
from numbergoup.pocket.square import SECTIONS
from numbergoup.pocket.words import ALSO_DONE
from numbergoup.service.book import Book
from numbergoup.square.stored import BOARD_VIEWS
from numbergoup.ui_mobile.companion import Companion
from numbergoup.wording.late import DO_LATE, NOT_NOW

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
        self.assertEqual(duty_marks(TODAY, TODAY), ("TODAY", "", ""))
        self.assertEqual(duty_marks(SATURDAY, TODAY), ("SAT", "is due Saturday", ""))
        self.assertEqual(duty_marks(MONDAY, TODAY), ("MISSED MON", "", "was due Monday"))

    def test_a_stored_view_is_checked(self) -> None:
        for view in BOARD_VIEWS:
            self.assertEqual(view_or_daily(view), view)
        for hostile in (None, 3, "", "weekly'; DROP TABLE tasks;--", ["daily"], "x" * 10_000):
            with self.subTest(hostile=hostile):
                self.assertEqual(view_or_daily(hostile), DAILY)
                self.assertEqual(list_or_daily(hostile), DAILY)
                self.assertEqual(side_or_quest(hostile), QUEST)
        self.assertEqual([list_or_daily(key) for key in LISTS], list(LISTS))
        self.assertEqual(list_or_daily(CHALLENGES), DAILY, "the old view reads as the dailies")
        self.assertEqual([side_or_quest(side) for side in SIDES], list(SIDES))


class CompanionBoardTests(BoardTestCase):
    def test_the_week_waiting_and_marked(self) -> None:
        board = self.companion.board()
        self.assertTrue(board.any_duties)
        marks = [(d.task.title, d.badge) for d in board.week]
        self.assertEqual(
            marks, [("Water plants", "TODAY"), ("Bins out", "MISSED MON"), ("Mow", "SAT")]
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

    def test_the_list_and_side_are_the_phones_own(self) -> None:
        self.assertEqual(self.companion.board_list(), DAILY, "at first")
        self.assertEqual(self.companion.board_side(), QUEST)
        self.companion.set_board_list(WEEKLY)
        self.companion.set_board_side(CHALLENGES)
        self.assertEqual(self.companion.board_list(), WEEKLY)
        self.assertEqual(self.companion.board_side(), CHALLENGES)
        self.assertFalse(is_shared(VIEW_SETTING) or is_shared(SIDE_SETTING), "the phone's own")
        self.assertEqual(self.changes, 0, "nothing to sync")
        self.companion.set_board_list("nonsense")
        self.companion.set_board_side("nonsense")
        self.assertEqual(self.companion.board_list(), DAILY)
        self.assertEqual(self.companion.board_side(), QUEST)
        with self.on_the_computer() as book:
            book.set_setting(VIEW_SETTING, {"view": "challenges"})  # damaged
            book.set_setting(SIDE_SETTING, "'; DROP TABLE settings; --")
        self.assertEqual(self.companion.board_list(), DAILY)
        self.assertEqual(self.companion.board_side(), QUEST)


@unittest.skipIf(ft is None, "Flet isn't installed")
class BoardScreenTests(BoardTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        self.host = FakeHost(self.companion)
        self.square = TownSquareScreen(self.host)
        self.square.refresh()

    def switch(self, name: str) -> ft.SegmentedButton:
        return find(self.square.control, ft.SegmentedButton, data=name)

    def choose(self, name: str, key: str) -> None:
        switch = self.switch(name)
        switch.selected = [key]
        fire(switch.on_change)

    def test_the_board_stacks_the_dailies_then_the_challenges(self) -> None:
        shown = texts(self.square.control)
        self.assertIn("Bounty Board", shown)
        board = self.companion.board()
        for item in board.challenges:
            self.assertIn(item.title, shown)
        challenges = {item.title for item in board.challenges}
        first_challenge = min(shown.index(title) for title in challenges)
        today = self.companion.today()
        daily = {item.title for item in [*today.duties, *today.daily]} - challenges
        dailies = [i for i, text in enumerate(shown) if text in daily]
        self.assertTrue(dailies, "some daily shows")
        self.assertLess(max(dailies), first_challenge, "the dailies, then the challenges")
        with self.assertRaises(AssertionError):
            self.switch("side")  # no Main Quest: the challenges only
        switch = self.switch("list")
        self.assertEqual(switch.selected, [DAILY])
        self.assertEqual(
            [segment.label for segment in switch.segments],
            ["Dailies", "Weeklies", "Monthlies", "Yearlies"],
        )
        self.choose("list", WEEKLY)
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        again = TownSquareScreen(self.host)
        again.refresh()
        self.assertEqual(find(again.control, ft.SegmentedButton, data="list").selected, [WEEKLY])
        check(again.control)

    def test_monthlies_and_yearlies_show_their_dates(self) -> None:
        from numbergoup.pocket.board import MONTHLY, YEARLY
        from numbergoup.pocket.words import NO_YEARLY

        with self.on_the_computer() as book:
            task = book.tasks.find("Mow")[0].task
            book.tasks.set_dated(task.id, 20)
        self.square.refresh()
        self.choose("list", MONTHLY)
        shown = texts(self.square.control)
        self.assertIn("20 DEC", shown)
        self.assertIn("Mow", " ".join(shown))
        self.choose("list", YEARLY)
        self.assertIn(NO_YEARLY, texts(self.square.control))
        self.assertEqual(self.companion.board_list(), YEARLY, "remembered")
        check(self.square.control)

    def test_choosing_weeklies_keeps_the_lists_place(self) -> None:
        rows = list(self.square.list.controls)
        switch = self.switch("list")
        self.choose("list", WEEKLY)
        kept = self.square.list.controls
        shared = min(len(rows), len(kept))
        self.assertTrue(all(kept[i] is rows[i] for i in range(shared)), "the same rows")
        self.assertIs(self.switch("list").selected[0], WEEKLY)
        self.assertIsNot(self.switch("list"), switch, "what's inside a row is new")
        self.assertIn("Mow", texts(self.square.control))

    def test_the_find_box_narrows_the_list(self) -> None:
        today = self.companion.today()
        title = (today.daily or today.duties)[0].title
        self.square.find_field.value = title.upper()
        fire(self.square.find_field.on_change)
        held = [n for n in walk(self.square.control) if isinstance(n, ft.GestureDetector)]
        challenges = len(self.companion.board().challenges)
        self.assertGreaterEqual(len(held) - challenges, 1)
        self.assertLess(len(held) - challenges, len(today.daily) + len(today.duties))
        self.square.find_field.value = "zzqx juggling"
        fire(self.square.find_field.on_change)
        from numbergoup.pocket.words import NOTHING_FOUND

        self.assertIn(NOTHING_FOUND, texts(self.square.control))
        self.choose("list", WEEKLY)
        self.assertIn(NOTHING_FOUND, texts(self.square.control))
        self.square.find_field.value = "mow"
        fire(self.square.find_field.on_change)
        self.assertIn("Mow", texts(self.square.control))
        self.assertNotIn("Bins out", texts(self.square.control))

    def test_weekly_holds_todays_and_missed_ones(self) -> None:
        self.choose("list", WEEKLY)
        shown = texts(self.square.control)
        for badge in ("TODAY", "SAT", "MISSED MON"):
            self.assertIn(badge, shown)
        held = [n for n in walk(self.square.control) if isinstance(n, ft.GestureDetector)]
        challenges = len(self.companion.board().challenges)
        self.assertEqual(len(held) - challenges, 2, "today's duty, and the missed one")
        waiting = [
            n
            for n in walk(self.square.control)
            if isinstance(n, ft.Container) and n.on_click and n.data not in SECTIONS
        ]
        self.assertEqual(len(waiting), 1, "Saturday's waits")
        fire(waiting[0].on_click)
        self.assertEqual(self.host.toasts[-1], "Mow is due Saturday.")
        check(self.square.control)

    def test_a_missed_duty_asks_then_is_done_late(self) -> None:
        self.choose("list", WEEKLY)
        missed = next(duty for duty in self.companion.board().week if duty.late)
        self.assertEqual(missed.task.title, "Bins out")
        for answer, done in ((NOT_NOW, False), (DO_LATE, True)):
            self.square._ask_late(missed.task, missed.late)
            dialog = self.host.page.show_dialog.call_args.args[0]
            self.assertIsInstance(dialog, ft.AlertDialog)
            self.assertIn("Bins out was due Monday", dialog.content.value)
            button = next(b for b in dialog.actions if b.content == answer)
            fire(button.on_click)
            late = [duty for duty in self.companion.board().week if duty.late]
            self.assertEqual(not late, done, answer)
        self.host.sounds.reward.assert_called_once()

    def test_once_everything_is_done_it_suggests_more(self) -> None:
        self.assertNotIn(ALSO_DONE, texts(self.square.control), "not while some are left")
        today = self.companion.today()
        for task in [*today.duties, *today.daily]:
            self.companion.complete(task.task_id)
        self.square.refresh()
        self.assertIn(ALSO_DONE, texts(self.square.control))
        suggested = self.companion.suggestions()
        for idea in suggested:
            self.assertIn(idea.title, texts(self.square.control))
        title = suggested[0].title
        fire(find(self.square.control, ft.OutlinedButton, data=title).on_click)
        self.host.sounds.reward.assert_called()
        self.assertNotIn(title, [item.title for item in self.companion.suggestions()])
        fire(find(self.square.control, ft.TextButton, data="other-ideas").on_click)
        self.assertNotEqual(self.companion.suggestions(), suggested[1:])
        check(self.square.control)

    def test_weekly_with_nothing_waiting_or_no_duties(self) -> None:
        from numbergoup.pocket.words import ALL_DONE_DUTIES, NO_DUTIES

        self.choose("list", WEEKLY)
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
        from numbergoup.pocket.words import NEW_SET, NO_CHALLENGES

        shown = texts(self.square.control)
        for item in self.companion.board().challenges:
            self.assertIn(item.title, shown)
        check(self.square.control)
        new_set = find(self.square.control, ft.OutlinedButton)
        self.assertEqual(new_set.content, NEW_SET)
        fire(new_set.on_click)
        self.assertEqual(self.host.toasts, [], "the new set arrives lit instead of a pop-up")
        lit = self.host.colours.primary_soft
        for item in self.companion.board().challenges:
            self.assertEqual(self.square.fresh.rows[("task", item.task_id)].bgcolor, lit)
        for item in self.companion.board().challenges:
            self.square._complete(item)
        self.assertIn(NO_CHALLENGES, texts(self.square.control))
        self.assertIn("Done today", texts(self.square.control))


if __name__ == "__main__":
    unittest.main()
