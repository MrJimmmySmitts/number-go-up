"""Tests for the Qt task boards: cards, press-and-hold, pages, filters, challenges, task menu."""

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
    from PySide6.QtGui import QContextMenuEvent, QEnterEvent, QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton, QWidget
    from qt_fakes import choosing, qt_app
    from shiboken6 import isValid
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import add_default_tasks, of_type, present
from sealbox.keys import ScryptCost

from numbergoup.catalogue import CATALOGUE
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.tasks import TaskState
from numbergoup.motion import MOTION_SETTING, Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

try:
    from numbergoup.ui_qt import hold as hold_module
    from numbergoup.ui_qt.gallery.board import GalleryBoard
    from numbergoup.ui_qt.gallery.challenges import ChallengeStrip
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
        # The task panels as format 2 stored them: three boards, one on each view.
        self.book.set_setting("tavern.layout", OLD_LAYOUT)
        # These are about the boards: Animations off keeps the hold's timer from waiting
        # on the panels' fade-in (test_qt_motion covers the animations).
        self.book.set_setting(MOTION_SETTING, Motion.OFF.value)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.settle()
        daily, duties, challenges = present(self.window.panels).boards
        self.daily = of_type(daily.view, GalleryBoard)
        self.duties = of_type(duties.view, GalleryBoard)
        self.challenges = of_type(challenges.view, ChallengeStrip)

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

    def titles(self, board: GalleryBoard | ChallengeStrip) -> list[str]:
        return [card.task.title for card in board.cards()]

    # ----- tests -----

    def test_holding_a_card_completes_it_and_it_leaves_the_list(self) -> None:
        card = self.daily.cards()[0]
        title = card.task.title
        self.hold_until_full(card)
        self.assertTrue(self.exact(title).done_today)
        self.assertNotIn(title, self.titles(self.daily))
        self.assertIn("1 done today", present(self.window.title_bar).info.text())
        done = [c.task.title for c in self.book.tasks.completed_today()]
        self.assertEqual(done, [title])

    def test_letting_go_too_soon_does_nothing(self) -> None:
        card = self.daily.cards()[0]
        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.settle()
        self.assertGreater(card.orb.progress, 0)
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.settle()
        self.assertFalse(self.book.tasks.find(card.task.title)[0].done_today)
        self.assertIn("Keep holding", self.status())
        self.assertEqual(card.orb.progress, 0)

    def test_the_cards_turn_a_page_at_a_time(self) -> None:
        gallery = self.daily.gallery
        self.assertGreater(gallery.pages, 1)
        back, forward = gallery.back, gallery.ahead
        self.assertFalse(back.isEnabled(), "nothing before the first page")
        self.assertTrue(forward.isVisibleTo(gallery))
        # Dots or a count, depending on how many pages fit (fonts change that).
        dots = gallery.dots
        if dots.dots:
            self.assertEqual(len(dots.dots), gallery.pages)
        else:
            self.assertEqual(dots.count.text(), f"1 / {gallery.pages}")

        forward.click()
        self.assertEqual(gallery.current, 1)
        self.assertTrue(back.isEnabled())
        per_page = gallery.columns * gallery.rows
        cards = self.daily.cards()
        self.assertTrue(cards[per_page].isVisible(), "the next page's first card shows")
        self.assertEqual(cards[per_page].pos(), QPoint(0, 0), "at the top left")
        self.assertFalse(cards[0].isVisible(), "the first page's cards are put away")

        gallery.dots.chosen.emit(0)  # a dot clicked
        self.assertEqual(gallery.current, 0)
        self.assertTrue(cards[0].isVisible())

    def test_the_wheel_turns_pages_and_refreshing_keeps_the_page(self) -> None:
        gallery = self.daily.gallery

        def wheel(notches: int) -> None:
            event = QWheelEvent(
                QPointF(10, 10),
                QPointF(10, 10),
                QPoint(0, 0),
                QPoint(0, -120 * notches),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase,
                False,
            )
            gallery.area.wheelEvent(event)

        wheel(1)
        self.assertEqual(gallery.current, 1)
        wheel(-1)
        self.assertEqual(gallery.current, 0)
        wheel(2)
        self.assertEqual(gallery.current, 2)
        self.daily.refresh()
        self.assertEqual(gallery.current, 2)

    def test_moving_while_holding_still_completes(self) -> None:
        card = self.daily.cards()[0]
        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=QPoint(100, 20))
        QTest.mouseMove(card, QPoint(40, 20))
        for _ in range(40):  # until the hold's timer has ticked, even on a busy machine
            self.settle()
            if card.orb.progress > 0:
                break
        self.assertGreater(card.orb.progress, 0, "no dragging to cancel the hold")
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(40, 20))
        self.settle()
        self.assertIn("Keep holding", self.status())

    def hold_duty_due(self, day: date) -> TaskCard:
        """Make Sweep the floor due on ``day`` only, and try holding its card."""
        task = self.book.tasks.find("Sweep the floor")[0].task
        self.book.tasks.set_schedule(task.id, 1 << day.weekday())
        self.settle()
        card = next(c for c in self.duties.cards() if c.task.id == task.id)
        self.window.begin_hold(card)
        return card

    def test_future_duties_are_locked(self) -> None:
        card = self.hold_duty_due(WEDNESDAY + timedelta(days=1))
        self.assertEqual(self.status(), "Sweep the floor is due Thursday.")
        self.assertEqual(card.orb.progress, 0)

    def test_missed_duties_say_when_they_were_due(self) -> None:
        card = self.hold_duty_due(WEDNESDAY - timedelta(days=1))
        self.assertEqual(self.status(), "Sweep the floor was due Tuesday.")
        self.assertEqual(card.orb.progress, 0)

    def test_search_and_filters(self) -> None:
        search = present(self.daily._search)
        QTest.keyClicks(search, "bed")
        self.daily._search_now()
        self.assertTrue(self.titles(self.daily))
        self.assertTrue(all("bed" in t.casefold() for t in self.titles(self.daily)))
        self.assertIn("found", self.daily._subtitle.text())
        search.clear()
        self.daily._set_rarity(Rarity.LEGENDARY)
        self.assertTrue(all(c.task.rarity is Rarity.LEGENDARY for c in self.daily.cards()))
        self.assertEqual(self.book.setting("daily.filters", {})["rarity"], "legendary")

    def messages(self, board: QWidget) -> list[str]:
        return [label.text() for label in board.findChildren(QLabel) if label.isVisible()]

    def test_empty_searches_explain_themselves_and_offer_to_add(self) -> None:
        present(self.daily._search).setText("zzqx juggling")
        self.daily._search_now()
        self.settle()
        self.assertTrue(any("Nothing matches" in t for t in self.messages(self.daily)))
        add = next(b for b in self.daily.findChildren(QPushButton) if "Add" in b.text())
        with mock.patch.object(self.window, "new_task") as new_task:
            add.click()
        self.assertEqual(new_task.call_args.args[0], "zzqx juggling")
        title = "Clean the oven"  # nothing else matches all its words
        self.book.tasks.log(self.exact(title).task.id)
        present(self.daily._search).setText(title)
        self.daily._search_now()
        self.settle()
        self.assertTrue(any("is done today" in t for t in self.messages(self.daily)))

    def test_empty_boards_without_a_search(self) -> None:
        from numbergoup.ui_qt.gallery import board

        sweep = self.book.tasks.find("Sweep the floor")[0].task
        self.book.tasks.set_schedule(sweep.id, 1 << 3)
        everything = self.book.tasks.daily("", None, None)
        finished = [replace(state, done_today=True) for state in everything]
        for found, expected in ((finished, board.ALL_DONE_DAILY), ([], board.NO_DAILY)):
            with mock.patch.object(self.book.tasks, "daily", return_value=found):
                self.daily.refresh()
            self.settle()
            self.assertTrue(any(expected in t for t in self.messages(self.daily)), expected)
        self.daily._set_rarity(Rarity.LEGENDARY)
        with mock.patch.object(self.book.tasks, "daily", return_value=[]):
            self.daily.refresh()
        self.settle()
        self.assertTrue(any("these filters" in t for t in self.messages(self.daily)))
        self.daily._set_rarity(None)
        with mock.patch.object(self.book.tasks, "weekly_duties", return_value=[]):
            self.duties.refresh()
        self.settle()
        self.assertTrue(any(board.NO_DUTIES in t for t in self.messages(self.duties)))
        done = [replace(duty, done=True) for duty in self.book.tasks.weekly_duties()]
        with mock.patch.object(self.book.tasks, "weekly_duties", return_value=done):
            self.duties.refresh()
        self.settle()
        self.assertTrue(any(board.ALL_DONE_DUTIES in t for t in self.messages(self.duties)))

    def test_a_long_search_shows_how_many_more(self) -> None:
        from numbergoup.ui_qt.gallery import board

        present(self.daily._search).setText("e")
        with mock.patch.object(board, "SEARCH_LIMIT", 2):
            self.daily._search_now()
        self.settle()
        self.assertEqual(len(self.daily.cards()), 2)
        self.assertTrue(any("more." in t for t in self.messages(self.daily)))

    def test_the_category_and_rarity_menus(self) -> None:
        from numbergoup.domain.categories import Category
        from numbergoup.ui_qt.gallery import board

        def choose(label: str) -> AbstractContextManager[object]:
            return choosing(board, label)

        with choose(Category.GARDEN.label):
            self.daily._choose_category()
        self.assertTrue(all(c.task.category is Category.GARDEN for c in self.daily.cards()))
        with choose("Rare"):
            self.daily._choose_rarity()
        self.assertTrue(all(c.task.rarity is Rarity.RARE for c in self.daily.cards()))
        with choose("All categories"):
            self.daily._choose_category()
        with choose("Any rarity"):
            self.daily._choose_rarity()
        self.assertEqual(
            self.book.setting("daily.filters", {}), {"category": None, "rarity": None}
        )

    def test_challenges_leave_when_done(self) -> None:
        cards = self.challenges.cards()
        self.assertEqual(len(cards), 4)
        for state in self.book.challenges.today():
            self.book.tasks.log(state.task.id)
        self.settle()
        self.assertEqual(self.challenges.cards(), [])
        texts = [w.text() for w in self.challenges.findChildren(QLabel) if w.isVisible()]
        self.assertTrue(any("Every challenge done" in t for t in texts), texts)

    def test_undo_brings_a_task_back(self) -> None:
        card = self.daily.cards()[0]
        title, task_id = card.task.title, card.task.id
        self.hold_until_full(card)
        self.window.undo_task(task_id)
        self.settle()
        self.assertIn(title, self.titles(self.daily))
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
