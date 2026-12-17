"""Tests for the phone's Town Square: its order, folding its sections, and the list's limit.

What's stored needs no Flet; the screen is drawn on a stand-in page (see ``phone_fakes``).
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, find, fire, texts, walk
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from test_phone_board import BoardTestCase

from numbergoup.domain.notes import NoteColour
from numbergoup.domain.settings import is_shared
from numbergoup.pocket.board import WEEKLY
from numbergoup.pocket.square import (
    ALL,
    BOARD,
    CHARACTER,
    DEFAULT_LIMIT,
    FOLDED_SETTING,
    JOURNAL,
    LIMIT_SETTING,
    LIMITS,
    SECTIONS,
    WIDGETS,
    limit_or_default,
    within,
)


class LimitTests(unittest.TestCase):
    def test_within_cuts_a_list_short(self) -> None:
        self.assertEqual(within([1, 2, 3, 4], 3), ([1, 2, 3], 1))
        self.assertEqual(within([1, 2], 3), ([1, 2], 0))
        self.assertEqual(within([1, 2, 3, 4], ALL), ([1, 2, 3, 4], 0), "nought shows them all")

    def test_a_stored_limit_is_checked(self) -> None:
        for limit in LIMITS:
            self.assertEqual(limit_or_default(limit), limit)
        for damaged in (None, 4, -1, "5", 5.0, True, [5], 10**9):
            self.assertEqual(limit_or_default(damaged), DEFAULT_LIMIT, repr(damaged))


class StoredTests(BoardTestCase):
    def test_folds_and_the_limit_are_the_phones_own(self) -> None:
        self.assertEqual(self.companion.folded(), frozenset(), "nothing folded at first")
        self.assertEqual(self.companion.board_limit(), DEFAULT_LIMIT)
        self.assertEqual(self.companion.fold(BOARD), {BOARD})
        self.assertEqual(self.companion.fold(JOURNAL), {BOARD, JOURNAL})
        self.assertEqual(self.companion.fold(BOARD), {JOURNAL}, "a second tap unfolds it")
        self.assertEqual(self.companion.fold("nonsense"), {JOURNAL}, "only real sections fold")
        self.companion.set_board_limit(8)
        self.assertEqual(self.companion.board_limit(), 8)
        self.companion.set_board_limit(7)
        self.assertEqual(self.companion.board_limit(), DEFAULT_LIMIT, "not one of the limits")
        self.assertFalse(is_shared(FOLDED_SETTING) or is_shared(LIMIT_SETTING))
        self.assertEqual(self.changes, 0, "nothing to sync")

    def test_damaged_folds_read_as_nothing_folded(self) -> None:
        for damaged in (
            "board",
            {"board": True},
            [JOURNAL] * 100,
            ["x" * 1000],
            ["'; DROP TABLE settings; --"],
        ):
            with self.subTest(damaged=str(damaged)[:30]), self.on_the_computer() as book:
                book.set_setting(FOLDED_SETTING, damaged)
            self.assertEqual(self.companion.folded(), frozenset())
        with self.on_the_computer() as book:
            book.set_setting(FOLDED_SETTING, [BOARD, 7, None, "nonsense"])
        self.assertEqual(self.companion.folded(), {BOARD}, "the good keys are kept")


@unittest.skipIf(ft is None, "Flet isn't installed")
class SquareScreenTests(BoardTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        self.companion.save_note(None, "Groceries", ["Milk"], NoteColour.GREEN)  # a widget
        self.host = FakeHost(self.companion)
        self.square = TownSquareScreen(self.host)
        self.square.refresh()

    def fold_row(self, section: str) -> ft.Container:
        return find(self.square.control, ft.Container, data=section)

    def tap(self, section: str) -> None:
        fire(self.fold_row(section).on_click)

    def held(self) -> int:
        """Return how many tasks are on the board to hold, the challenges left out."""
        rows = [n for n in walk(self.square.control) if isinstance(n, ft.GestureDetector)]
        return len(rows) - len(self.companion.board().challenges)

    def test_the_board_is_under_the_character_then_the_journal_then_the_widgets(self) -> None:
        shown = texts(self.square.control)
        level = next(i for i, text in enumerate(shown) if text.startswith("Level "))
        board = shown.index("Bounty Board")
        journal = next(i for i, text in enumerate(shown) if text.startswith("Journal"))
        glance = shown.index("At a glance")
        self.assertLess(level, board)
        self.assertLess(board, journal)
        self.assertLess(journal, glance)
        self.assertIn("GROCERIES", shown[glance:], "the widgets under their banner")
        for section in SECTIONS:
            self.fold_row(section)  # each section has its fold row
        check(self.square.control)

    def test_a_tap_folds_a_section_to_its_title_and_it_stays_folded(self) -> None:
        self.tap(BOARD)
        shown = texts(self.square.control)
        self.assertIn("Bounty Board", shown)
        rows = [n for n in walk(self.square.control) if isinstance(n, ft.GestureDetector)]
        self.assertEqual(rows, [], "no tasks or challenges while the board is folded")
        self.assertNotIn("Daily", shown)
        self.tap(CHARACTER)
        self.tap(JOURNAL)
        self.tap(WIDGETS)
        shown = texts(self.square.control)
        self.assertNotIn("STR 1", shown, "the character's stats are folded away")
        self.assertNotIn("GROCERIES", shown)
        self.assertNotIn(self.square.journal_field, walk(self.square.control))
        self.assertEqual(self.companion.folded(), set(SECTIONS))
        from numbergoup.ui_mobile.views.square_view import TownSquareScreen

        again = TownSquareScreen(self.host)  # (the app opened again)
        again.refresh()
        self.assertNotIn("GROCERIES", texts(again.control), "still folded")
        fire(find(again.control, ft.Container, data=BOARD).on_click)
        self.assertGreater(
            len([n for n in walk(again.control) if isinstance(n, ft.GestureDetector)]), 0
        )
        check(again.control)

    def test_the_list_shows_the_limit_then_show_all(self) -> None:
        today = self.companion.today()
        total = len(today.duties) + len(today.daily)
        self.assertGreater(total, 3, "enough tasks to cut short")
        self.companion.set_board_limit(3)
        self.square.refresh()
        self.assertEqual(self.held(), 3)
        more = find(self.square.control, ft.TextButton, content=f"Show all ({total - 3} more)")
        fire(more.on_click)
        self.assertEqual(self.held(), total)
        fewer = find(self.square.control, ft.TextButton, content="Show fewer")
        fire(fewer.on_click)
        self.assertEqual(self.held(), 3)

        self.square.find_field.value = " "  # a blank search cuts it short still
        fire(self.square.find_field.on_change)
        self.assertEqual(self.held(), 3)
        word = today.daily[-1].title.split()[0]
        self.square.find_field.value = word  # a search shows every task found
        fire(self.square.find_field.on_change)
        found = [i for i in [*today.duties, *today.daily] if word.casefold() in i.title.casefold()]
        self.assertEqual(self.held(), len(found))
        with self.assertRaises(AssertionError):
            find(self.square.control, ft.TextButton, content="Show fewer")
        self.square.find_field.value = ""
        fire(self.square.find_field.on_change)

        self.companion.set_board_limit(ALL)
        self.square.refresh()
        self.assertEqual(self.held(), total, "All shows every task, with no button")
        self.assertFalse(
            any(
                isinstance(n, ft.TextButton) and str(n.content).startswith("Show")
                for n in walk(self.square.control)
            )
        )

    def test_the_weeklies_are_cut_short_too(self) -> None:
        self.companion.set_board_limit(3)
        with self.on_the_computer() as book:
            from test_phone_board import TODAY

            from numbergoup.domain.rarity import Rarity
            from numbergoup.domain.schedule import weekday_bit
            from numbergoup.domain.skills import DEFAULT_SKILL

            for title in ("Sweep", "Dust", "Mop"):
                book.tasks.add(title, Rarity.COMMON, (DEFAULT_SKILL,), weekdays=weekday_bit(TODAY))
        self.square.refresh()
        switch = find(self.square.control, ft.SegmentedButton, data="list")
        switch.selected = [WEEKLY]
        fire(switch.on_change)
        duties, _ = self.companion.board().duties(WEEKLY)
        self.assertGreater(len(duties), 3)
        find(self.square.control, ft.TextButton, content=f"Show all ({len(duties) - 3} more)")

    def test_the_limit_is_chosen_on_the_theme_screen(self) -> None:
        from numbergoup.ui_mobile.views.theme_view import theme_screen

        screen = theme_screen(self.host)
        group = next(
            n
            for n in walk(screen)
            if isinstance(n, ft.RadioGroup) and n.value == str(DEFAULT_LIMIT)
        )
        fire(group.on_change, SimpleNamespace(control=SimpleNamespace(value="8")))
        self.assertEqual(self.companion.board_limit(), 8)
        check(screen)
