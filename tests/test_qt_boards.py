"""Tests for the Bounty Board's tasks (Qt): cards, holding, the lists, filters, challenges."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QAction, QContextMenuEvent, QEnterEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton, QWidget
    from qt_fakes import choosing, qt_app
    from shiboken6 import isValid
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, of_type, present
from sealbox.keys import ScryptCost

from numbergoup.catalogue import CATALOGUE
from numbergoup.domain.categories import Category
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.tasks import TaskState
from numbergoup.motion import MOTION_SETTING, Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

try:
    from numbergoup.ui_qt import hold as hold_module
    from numbergoup.ui_qt.bounty import task_list, tools
    from numbergoup.ui_qt.gallery.task_card import TaskCard
except ImportError:  # no PySide6
    hold_module = None  # type: ignore[assignment]

CHEAP = ScryptCost(n=2**10)
WEDNESDAY = date(2026, 12, 2)  # mid-week, so the week has days before and after it


OLD_LAYOUT = json.dumps({"format": 2, "panels": [
    {"panel": key, "column": column, "row": row, "size": size}
    for key, column, row, size in (
        ("stats", 0, 0, "wide"), ("taproom", 2, 0, "small"), ("routine", 3, 0, "small"),
        ("daily", 0, 1, "square"), ("journal", 2, 1, "wide"), ("notes", 2, 2, "wide"),
        ("duties", 0, 3, "wide"), ("challenges", 2, 3, "wide"),
    )]})  # fmt: skip
EVERYDAY_IDEAS = {item.title for item in CATALOGUE if item.question in ("every_day", "would_like")}


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtBoardTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(
            database,
            clock=lambda: WEDNESDAY,
            now=lambda: datetime(2026, 12, 2, 12, tzinfo=UTC),
        )
        add_default_tasks(self.book)
        for state in self.book.tasks.states():  # enough cards for a few pages
            if state.task.title in EVERYDAY_IDEAS:
                self.book.tasks.set_starred(state.task.id, True)
        # The task panels as format 2 stored them, which open as one Bounty Board.
        self.book.set_setting("tavern.layout", OLD_LAYOUT)
        # These are about the boards: Animations off keeps the hold's timer from waiting
        # on the panels' fade-in (test_qt_motion covers the animations).
        self.book.set_setting(MOTION_SETTING, Motion.OFF.value)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.settle()
        board = present(self.window.panels).board
        self.tasks, self.tools, self.quest = board.tasks, board.tools, board.quest

    def tearDown(self) -> None:
        self.window.close()
        self._dir.cleanup()

    # ----- helpers -----

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def status(self) -> str:
        return present(self.window._status).text()

    def exact(self, title: str) -> TaskState:
        """Return the task called ``title`` (a search also finds others like it)."""
        return next(s for s in self.book.tasks.find(title) if s.task.title == title)

    def hold_until_full(self, card: TaskCard) -> None:
        """Press the card, jump the clock past its hold time, then let go."""
        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        later = time.monotonic() + 30
        # Only the hold code sees the jump (patching time.monotonic itself would freeze settle()).
        frozen = mock.Mock(monotonic=mock.Mock(return_value=later))
        with mock.patch.object(hold_module, "time", frozen):
            for _ in range(40):  # until the hold's timer has ticked, even on a busy machine
                self.settle()
                if not isValid(card) or card.done:
                    break
        if isValid(card):  # a completed card leaves the board (and may be gone already)
            QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.settle()

    def hold_half_way(self, card: TaskCard, at: QPoint, move_to: QPoint | None = None) -> None:
        """Press the card, and wait until its ring shows half its hold time.

        The hold's clock is stopped there until the test ends. On the real one, a busy machine
        can miss the charging altogether: no tick yet, or the first one after the ring is full.
        """
        clock = mock.Mock(monotonic=mock.Mock(return_value=0.0))
        self.enterContext(mock.patch.object(hold_module, "time", clock))
        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=at)
        if move_to is not None:
            QTest.mouseMove(card, move_to)
        clock.monotonic.return_value = card.task.rarity.hold_ms / 1000 / 2
        for _ in range(40):  # until the hold's timer has ticked, even on a busy machine
            self.settle()
            if card.orb.progress > 0:
                break

    def titles(self) -> list[str]:
        return [card.task.title for card in self.tasks.cards()]

    def weekly(self) -> list[TaskCard]:
        """Show the Weeklies, and return their cards."""
        self.tasks.show_list("duties")
        return self.tasks.cards()

    def search(self, text: str) -> None:
        self.tools.search.setText(text)
        self.tools.search_now()

    # ----- tests -----

    def test_holding_a_card_completes_it_and_it_leaves_the_list(self) -> None:
        card = self.tasks.cards()[0]
        title = card.task.title
        self.hold_until_full(card)
        self.assertTrue(self.exact(title).done_today)
        self.assertNotIn(title, self.titles())
        self.assertIn("1 done today", present(self.window.title_bar).info.text())
        done = [c.task.title for c in self.book.tasks.completed_today()]
        self.assertEqual(done, [title])

    def test_letting_go_too_soon_does_nothing(self) -> None:
        card = self.tasks.cards()[0]
        self.hold_half_way(card, QPoint(20, 20))
        self.assertAlmostEqual(card.orb.progress, 0.5)
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.settle()
        self.assertFalse(self.book.tasks.find(card.task.title)[0].done_today)
        self.assertIn("Keep holding", self.status())
        self.assertEqual(card.orb.progress, 0)

    def test_moving_while_holding_still_completes(self) -> None:
        card = self.tasks.cards()[0]
        self.hold_half_way(card, QPoint(100, 20), move_to=QPoint(40, 20))
        self.assertAlmostEqual(card.orb.progress, 0.5, msg="no dragging to cancel the hold")
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(40, 20))
        self.settle()
        self.assertIn("Keep holding", self.status())

    def hold_duty_due(self, day: date) -> TaskCard:
        """Make Sweep the floor due on ``day`` only, and try holding its card."""
        task = self.book.tasks.find("Sweep the floor")[0].task
        self.book.tasks.set_schedule(task.id, 1 << day.weekday())
        self.settle()
        card = next(c for c in self.weekly() if c.task.id == task.id)
        self.window.begin_hold(card)
        return card

    def test_future_duties_are_locked(self) -> None:
        card = self.hold_duty_due(WEDNESDAY + timedelta(days=1))
        self.assertEqual(self.status(), "Sweep the floor is due Thursday.")
        self.assertEqual(card.orb.progress, 0)

    def test_missed_duties_charge_to_be_done_late(self) -> None:
        from numbergoup.ui_qt.main_window import completion

        # A busy machine can fill the charge while this waits: answer the question then,
        # or its window would wait for a click for ever.
        with mock.patch.object(completion, "do_late", return_value=False) as asked:
            card = self.hold_duty_due(WEDNESDAY - timedelta(days=1))
            self.assertIsNone(card.locked)
            self.assertEqual(card.late, "was due Tuesday")
            for _ in range(100):  # until it charges: a busy machine is slow to start
                if card.orb.progress > 0 or asked.called:
                    break
                QTest.qWait(20)
            self.assertTrue(card.orb.progress > 0 or asked.called, "it charges, and asks")
            self.window.end_hold(card, quiet=True)

    def test_search_and_filters(self) -> None:
        self.tasks.show_list("duties")
        QTest.keyClicks(self.tools.search, "bed")
        self.tools.search_now()
        self.assertEqual(self.tasks.list_key, "daily", "a search shows the dailies")
        self.assertTrue(self.titles())
        self.assertTrue(all("bed" in t.casefold() for t in self.titles()))
        self.assertIn("found", self.tasks.subtitle.text())
        self.tools.search.clear()
        self.tools.set_rarity(Rarity.LEGENDARY)
        self.assertTrue(all(c.task.rarity is Rarity.LEGENDARY for c in self.tasks.cards()))

    def test_filters_start_afresh_each_launch(self) -> None:
        self.tools.set_rarity(Rarity.COMMON)
        self.tools.set_category(Category.SELF_CARE)
        again = task_list.TaskList(self.window)
        self.addCleanup(again.deleteLater)
        self.assertIsNone(again.category)
        self.assertIsNone(again.rarity)
        self.assertNotIn("filtered", again.subtitle.text())

    def test_a_filtered_board_says_so_and_never_claims_all_done(self) -> None:
        self.tools.set_rarity(Rarity.COMMON)
        self.tools.set_category(Category.SELF_CARE)
        for card in self.tasks.cards():
            self.book.tasks.log(card.task.id)
        self.settle()
        self.assertEqual(self.tasks.cards(), [])
        self.assertIn("filtered: Self-care, Common", self.tasks.subtitle.text())
        messages = self.messages(self.tasks)
        self.assertFalse(any("All done for today" in t for t in messages), messages)
        self.assertTrue(any(task_list.ALL_DONE_FILTERED in t for t in messages), messages)
        self.assertTrue(self.tasks.clear_filters.isVisible())
        self.tasks.clear_filters.click()
        self.settle()
        self.assertFalse(self.tasks.filtered)
        self.assertFalse(self.tasks.clear_filters.isVisible())
        self.assertIn("All categories", self.tools.category_button.text())
        self.assertIn("Any rarity", self.tools.rarity_button.text())
        self.assertTrue(self.tasks.cards(), "every other daily task shows again")

    def test_the_dailies_match_the_mini_window(self) -> None:
        from numbergoup.pocket.today import today_of

        sweep = self.exact("Sweep the floor").task
        self.book.tasks.set_schedule(sweep.id, 1 << WEDNESDAY.weekday())
        first = next(c for c in self.tasks.cards() if c.task.id != sweep.id)
        done_title, done_id = first.task.title, first.task.id
        self.book.tasks.log(done_id)
        self.settle()
        today = today_of(self.book)
        shown = (*today.duties, *today.daily[: task_list.SEARCH_LIMIT])  # the rest: "+ N more"
        self.assertEqual([c.task.id for c in self.tasks.cards()], [i.task_id for i in shown])
        self.assertEqual(self.tasks.cards()[0].task.id, sweep.id, "today's duties come first")
        messages = self.messages(self.tasks)
        for heading in (task_list.DUTIES_TODAY, task_list.DAILY_HEADING, task_list.DONE_TODAY):
            self.assertIn(heading, messages)
        self.assertIn(done_title, messages, "Done today lists it")
        undo = next(b for b in self.tasks.findChildren(QPushButton) if b.text() == "Undo")
        undo.click()
        self.settle()
        self.assertIn(done_title, self.titles())
        self.assertNotIn(task_list.DONE_TODAY, self.messages(self.tasks))

    def messages(self, board: QWidget) -> list[str]:
        return [label.text() for label in board.findChildren(QLabel) if label.isVisible()]

    def test_empty_searches_explain_themselves_and_offer_to_add(self) -> None:
        self.search("zzqx juggling")
        self.settle()
        self.assertTrue(any("Nothing matches" in t for t in self.messages(self.tasks)))
        add = next(b for b in self.tasks.findChildren(QPushButton) if "Add “" in b.text())
        with mock.patch.object(self.window, "new_task") as new_task:
            add.click()
        self.assertEqual(new_task.call_args.args[0], "zzqx juggling")
        title = "Clean the oven"  # nothing else matches all its words
        self.book.tasks.log(self.exact(title).task.id)
        self.search(title)
        self.settle()
        self.assertTrue(any("is done today" in t for t in self.messages(self.tasks)))

    def test_empty_boards_without_a_search(self) -> None:
        sweep = self.book.tasks.find("Sweep the floor")[0].task
        self.book.tasks.set_schedule(sweep.id, 1 << 3)
        everything = self.book.tasks.daily("", None, None)
        finished = [replace(state, done_today=True) for state in everything]
        for found, expected in ((finished, task_list.ALL_DONE_DAILY), ([], task_list.NO_DAILY)):
            with mock.patch.object(self.book.tasks, "daily", return_value=found):
                self.tasks.refresh()
            self.settle()
            self.assertTrue(any(expected in t for t in self.messages(self.tasks)), expected)
        with mock.patch.object(self.book.tasks, "daily", return_value=[]):
            self.tools.set_rarity(Rarity.LEGENDARY)
        self.settle()
        self.assertTrue(any("these filters" in t for t in self.messages(self.tasks)))
        self.tools.set_rarity(None)
        with mock.patch.object(self.book.tasks, "weekly_duties", return_value=[]):
            self.tasks.show_list("duties")
        self.settle()
        self.assertTrue(any(task_list.NO_DUTIES in t for t in self.messages(self.tasks)))
        done = [replace(duty, done=True) for duty in self.book.tasks.weekly_duties()]
        with mock.patch.object(self.book.tasks, "weekly_duties", return_value=done):
            self.tasks.refresh()
        self.settle()
        self.assertTrue(any(task_list.ALL_DONE_DUTIES in t for t in self.messages(self.tasks)))

    def test_a_long_search_shows_how_many_more(self) -> None:
        with mock.patch.object(task_list, "SEARCH_LIMIT", 2):
            self.search("e")
        self.settle()
        self.assertEqual(len(self.tasks.cards()), 2)
        self.assertTrue(any("more." in t for t in self.messages(self.tasks)))

    def test_every_task_is_in_one_scrolling_list(self) -> None:
        cards = self.tasks.cards()
        self.assertGreater(len(cards), 8, "no pages: the whole list")
        tops = [card.y() for card in cards]
        self.assertEqual(tops, sorted(tops), "one under another")
        self.assertTrue(self.tasks.rows.verticalScrollBar().maximum() > 0, "it scrolls")

    def test_the_category_and_rarity_menus(self) -> None:
        from numbergoup.domain.categories import Category

        def choose(label: str) -> AbstractContextManager[object]:
            return choosing(tools, label)

        with choose(Category.GARDEN.label):
            self.tools.category_button.click()
        self.assertTrue(all(c.task.category is Category.GARDEN for c in self.tasks.cards()))
        with choose("Rare"):
            self.tools.rarity_button.click()
        self.assertTrue(all(c.task.rarity is Rarity.RARE for c in self.tasks.cards()))
        with choose("All categories"):
            self.tools.category_button.click()
        with choose("Any rarity"):
            self.tools.rarity_button.click()
        self.assertFalse(self.tasks.filtered)

    def test_challenges_leave_when_done(self) -> None:
        cards = self.quest.cards()
        self.assertEqual(len(cards), 4)
        for state in self.book.challenges.today():
            self.book.tasks.log(state.task.id)
        self.settle()
        self.assertEqual(self.quest.cards(), [])
        texts = [w.text() for w in self.quest.findChildren(QLabel) if w.isVisible()]
        self.assertTrue(any("Every challenge done" in t for t in texts), texts)

    def test_undo_brings_a_task_back(self) -> None:
        card = self.tasks.cards()[0]
        title, task_id = card.task.title, card.task.id
        self.hold_until_full(card)
        self.window.undo_task(task_id)
        self.settle()
        self.assertIn(title, self.titles())
        self.assertIn("Undone", self.status())

    def test_task_menu_pins_and_schedules(self) -> None:
        from numbergoup.ui_qt.task_menu import build_task_menu

        state = self.exact("Water the garden")
        menu = build_task_menu(self.window, state)
        labels = [a.text() for a in menu.actions() if a.text()]
        self.assertEqual(
            labels,
            ["Pin to Daily tasks" if not state.task.starred else "Unpin from Daily tasks",
             "Schedule", "Rarity", "Stats", "Category", "Rename…", "Delete from catalogue"],
        )  # fmt: skip
        next(a for a in menu.actions() if "Daily tasks" in a.text()).trigger()
        self.assertNotEqual(self.exact("Water the garden").task.starred, state.task.starred)
        schedule = of_type(next(a for a in menu.actions() if a.text() == "Schedule").menu(), QMenu)
        next(a for a in schedule.actions() if a.text() == "Every day").trigger()
        self.assertTrue(self.exact("Water the garden").task.is_every_day)

    def test_monthly_and_yearly_from_the_menu_and_their_lists(self) -> None:
        from numbergoup.ui_qt import task_menu
        from numbergoup.ui_qt.task_menu import build_task_menu

        def schedule_item(text: str) -> QAction:
            menu = build_task_menu(self.window, self.exact("Water the garden"))
            schedule = of_type(next(a for a in menu.actions() if a.text() == "Schedule").menu(),
                               QMenu)  # fmt: skip
            return next(a for a in schedule.actions() if a.text().startswith(text))

        with mock.patch.object(task_menu, "pick_dated", return_value=None):
            schedule_item("Monthly").trigger()
        self.assertFalse(self.exact("Water the garden").task.is_dated, "cancelled")
        with mock.patch.object(task_menu, "pick_dated", return_value=(20, 0)) as pick:
            schedule_item("Monthly").trigger()
        self.assertEqual(pick.call_args.kwargs["yearly"], False)
        self.assertEqual(self.exact("Water the garden").task.schedule, "Monthly on the 20th")
        item = schedule_item("Monthly on the 20th")
        self.assertTrue(item.isChecked())
        self.tasks.show_list("monthly")
        self.settle()
        (card,) = self.tasks.cards()
        self.assertEqual(card.locked, "is due 20 December")
        self.assertNotIn("Water the garden", [c.task.title for c in self.weekly()])
        with mock.patch.object(task_menu, "pick_dated", return_value=(25, 12)):
            schedule_item("Yearly").trigger()
        self.tasks.show_list("yearly")
        self.settle()
        self.assertEqual([c.task.title for c in self.tasks.cards()], ["Water the garden"])
        self.tasks.show_list("monthly")
        self.settle()
        self.assertEqual(self.tasks.cards(), [])
        self.assertTrue(any(task_list.NO_MONTHLY in t for t in self.messages(self.tasks)))

    def test_task_menu_renames_deletes_and_undoes(self) -> None:
        from numbergoup.ui_qt import task_menu
        from numbergoup.ui_qt.task_menu import build_task_menu

        state = self.exact("Water the garden")
        menu = build_task_menu(self.window, state)
        rename = next(a for a in menu.actions() if a.text() == "Rename…")
        with mock.patch.object(task_menu, "QInputDialog") as ask:
            ask.getText.return_value = ("Water the veg patch", False)
            rename.trigger()
            self.assertTrue(self.book.tasks.find("Water the garden"), "cancelled")
            ask.getText.return_value = ("Water the veg patch", True)
            rename.trigger()
        self.assertTrue(self.book.tasks.find("Water the veg patch"))
        state = self.book.tasks.find("Water the veg patch")[0]
        menu = build_task_menu(self.window, state)
        remove = next(a for a in menu.actions() if a.text() == "Delete from catalogue")
        with mock.patch.object(task_menu.QMessageBox, "question") as question:
            question.return_value = task_menu.QMessageBox.StandardButton.No
            remove.trigger()
            self.assertTrue(self.book.tasks.find("Water the veg patch"), "kept")
            question.return_value = task_menu.QMessageBox.StandardButton.Yes
            remove.trigger()
        self.assertEqual(self.book.tasks.find("Water the veg patch"), [])
        done = self.book.tasks.find("Do the dishes")[0]
        self.book.tasks.log(done.task.id)
        menu = build_task_menu(self.window, self.book.tasks.find("Do the dishes")[0])
        menu.actions()[0].trigger()
        self.assertEqual(menu.actions()[0].text(), "Undo today's completion")
        self.assertFalse(self.book.tasks.find("Do the dishes")[0].done_today)

    def test_a_card_hints_shows_its_streak_and_opens_its_menu(self) -> None:
        from numbergoup.ui_qt.gallery.task_card import TaskCard

        state = self.book.tasks.find("Do the dishes")[0]
        card = TaskCard(self.window, replace(state, streak=3))
        self.addCleanup(card.deleteLater)
        labels = [label.text() for label in card.findChildren(QLabel)]
        self.assertIn("▲3", labels)
        card.enterEvent(QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
        self.assertIn("press and hold to complete", self.status())
        card.leaveEvent(None)
        card.locked = "is due Friday"
        card.enterEvent(QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
        self.assertIn("is due Friday", self.status())
        card.locked = None
        card.orb.set_done()
        card.enterEvent(QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
        self.assertIn("done today", self.status())
        with mock.patch.object(self.window, "task_menu") as task_menu:
            card.contextMenuEvent(
                QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(5, 5), QPoint(50, 50))
            )
        self.assertEqual(task_menu.call_args.args[1], card.state)
        with mock.patch.object(self.window, "begin_hold") as begin:
            QTest.mousePress(card, Qt.MouseButton.RightButton, pos=QPoint(5, 5))
            QTest.mouseRelease(card, Qt.MouseButton.RightButton, pos=QPoint(5, 5))
        begin.assert_not_called()

    def test_the_new_task_window_makes_monthly_and_yearly_tasks(self) -> None:
        from numbergoup.ui_qt.windows import new_task_dialog
        from numbergoup.ui_qt.windows.dated_picker import DatedPicker

        dialog = self.window.new_task("Renew the rego")
        dialog.toggle_day(1)
        with mock.patch.object(new_task_dialog, "pick_dated", return_value=(3, 3)):
            dialog.choose_dated(yearly=True)
        self.assertEqual((dialog.weekdays, dialog.dated), (0, (3, 3)), "one way at a time")
        self.assertIn("Yearly on 3 Mar", dialog.schedule_note())
        dialog.choose_dated(yearly=True)  # on already: turns it off
        self.assertEqual(dialog.dated, (0, 0))
        with mock.patch.object(new_task_dialog, "pick_dated", return_value=(14, 0)):
            dialog.choose_dated(yearly=False)
        dialog.toggle_every_day()
        self.assertEqual(dialog.dated, (0, 0), "every day replaces it")
        with mock.patch.object(new_task_dialog, "pick_dated", return_value=(14, 0)):
            dialog.choose_dated(yearly=False)
        dialog.add()
        task = self.exact("Renew the rego").task
        self.assertEqual((task.month_day, task.month, task.due_from), (14, 0, WEDNESDAY))

        picker = DatedPicker(self.window, DEFAULT_THEME, yearly=True, current=(31, 1))
        self.assertEqual(picker.chosen(), (31, 1))
        picker.month.setCurrentIndex(1)  # February
        self.assertEqual(picker.chosen(), (29, 2), "held to February's days")
        self.assertIn("last day", picker.note.text())
        monthly = DatedPicker(self.window, DEFAULT_THEME, yearly=False, current=(3, 3))
        self.assertEqual(monthly.chosen(), (1, 0), "a yearly date isn't a monthly day")
        self.assertFalse(monthly.month.isVisibleTo(monthly))
        picker.reject()
        monthly.reject()

    def test_new_opens_the_dialog_prefilled(self) -> None:
        dialog = self.window.new_task("Juggle")
        self.assertEqual(dialog.title_box.text(), "Juggle")
        dialog.reject()


class CelebrationTextTests(unittest.TestCase):
    def test_what_the_toast_says(self) -> None:
        from numbergoup.ui_qt.rewards import celebration

        plain = Outcome(xp=10, coin=1, bonus_percent=0, character_level_up=None,
                        new_records=[], rarity=Rarity.COMMON, task=None)  # fmt: skip
        self.assertIsNone(celebration(plain, DEFAULT_THEME))
        levelled = Outcome(xp=10, coin=1, bonus_percent=0, character_level_up=3,
                           new_records=["Best day yet"], rarity=Rarity.COMMON,
                           task=None)  # fmt: skip
        headings, lines, fill = present(celebration(levelled, DEFAULT_THEME))
        self.assertEqual(headings, ["LEVEL UP", "NEW RECORD"])
        self.assertEqual(lines[1:], ["Best day yet"])
        self.assertEqual(fill, DEFAULT_THEME.primary)


if __name__ == "__main__":
    unittest.main()
