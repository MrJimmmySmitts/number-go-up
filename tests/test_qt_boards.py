"""Tests for the Qt task boards: cards, press-and-hold, pages, filters, challenges, the task menu."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.palette import LIGHT
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

try:
    from numbergoup.ui_qt import hold as hold_module
except ImportError:  # no PySide6
    hold_module = None  # type: ignore[assignment]

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class QtBoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.settle()
        self.daily, self.duties, self.challenges = self.window.boards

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
        return self.window._status.text()

    def hold_until_full(self, card: object) -> None:
        """Press the card, jump the clock past its hold time, then let go."""
        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        later = time.monotonic() + 30
        # Only the hold code sees the jump (patching time.monotonic itself would freeze settle()).
        frozen = mock.Mock(monotonic=mock.Mock(return_value=later))
        with mock.patch.object(hold_module, "time", frozen):
            self.settle()
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.settle()

    def titles(self, board: object) -> list[str]:
        return [card.task.title for card in board.cards()]

    # ----- tests -----

    def test_holding_a_card_completes_it_and_it_leaves_the_list(self) -> None:
        card = self.daily.cards()[0]
        title = card.task.title
        self.hold_until_full(card)
        self.assertTrue(self.book.tasks.find(title)[0].done_today)
        self.assertNotIn(title, self.titles(self.daily))
        self.assertIn("1 done today", self.window.title_bar.info.text())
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
        back, forward = gallery.arrows
        self.assertFalse(back.isVisibleTo(gallery), "nothing before the first page")
        self.assertTrue(forward.isVisibleTo(gallery))
        self.assertEqual(len(gallery.dots.dots), gallery.pages)
        self.assertEqual(gallery.dots.dots[0].property("current"), True)

        forward.click()
        self.assertEqual(gallery.current, 1)
        self.assertTrue(back.isVisibleTo(gallery))
        self.settle(0.4)  # the glide
        first = self.daily.cards()[gallery.paging.per_page]
        place = first.mapTo(gallery.rail.viewport(), QPoint(0, 0)).x()
        self.assertEqual(place, gallery.paging.margin, "the page's first card sits in focus")

        gallery.dots.dots[0].click()
        self.assertEqual(gallery.current, 0)
        gallery.fades[1].setVisible(True)
        QTest.mouseClick(gallery.fades[1], Qt.MouseButton.LeftButton)
        self.assertEqual(gallery.current, 1, "clicking the faded next page turns to it")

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
            gallery.rail.wheelEvent(event)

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
        self.settle()
        self.assertGreater(card.orb.progress, 0, "no dragging to cancel the hold")
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=QPoint(40, 20))
        self.settle()
        self.assertIn("Keep holding", self.status())

    def test_future_duties_are_locked(self) -> None:
        task = self.book.tasks.find("Sweep the floor")[0].task
        tomorrow = self.book.today() + timedelta(days=1)
        self.book.tasks.set_schedule(task.id, 1 << tomorrow.weekday())
        self.settle()
        card = next(c for c in self.duties.cards() if c.task.id == task.id)
        self.assertIsNotNone(card.locked)
        self.window.begin_hold(card)
        self.assertIn("is due", self.status())
        self.assertEqual(card.orb.progress, 0)

    def test_search_and_filters(self) -> None:
        search = self.daily._search
        QTest.keyClicks(search, "bird")
        self.daily._search_now()
        self.assertTrue(self.titles(self.daily))
        self.assertTrue(all("bird" in t.casefold() for t in self.titles(self.daily)))
        self.assertIn("found", self.daily._subtitle.text())
        search.clear()
        self.daily._set_rarity(Rarity.LEGENDARY)
        self.assertTrue(all(c.task.rarity is Rarity.LEGENDARY for c in self.daily.cards()))
        self.assertEqual(self.book.setting("daily.filters", {})["rarity"], "legendary")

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

        state = self.book.tasks.find("Water the garden")[0]
        menu = build_task_menu(self.window, state)
        labels = [a.text() for a in menu.actions() if a.text()]
        self.assertEqual(
            labels,
            ["Pin to Daily tasks" if not state.task.starred else "Unpin from Daily tasks",
             "Schedule", "Rarity", "Category", "Skills", "Rename…", "Delete from catalogue"],
        )  # fmt: skip
        next(a for a in menu.actions() if "Daily tasks" in a.text()).trigger()
        self.assertNotEqual(
            self.book.tasks.find("Water the garden")[0].task.starred, state.task.starred
        )
        schedule = next(a for a in menu.actions() if a.text() == "Schedule").menu()
        next(a for a in schedule.actions() if a.text() == "Every day").trigger()
        self.assertTrue(self.book.tasks.find("Water the garden")[0].task.is_every_day)

    def test_new_opens_the_dialog_prefilled(self) -> None:
        dialog = self.window.new_task("Juggle")
        self.assertEqual(dialog.title_box.text(), "Juggle")
        dialog.reject()


class CelebrationTextTests(unittest.TestCase):
    def test_what_the_toast_says(self) -> None:
        from numbergoup.ui_qt.rewards import celebration

        plain = Outcome(awards={Skill.MIGHT: 10}, bonus_percent=0, skill_level_ups=[],
                        character_level_up=None, new_records=[], rarity=Rarity.COMMON, task=None)  # fmt: skip
        self.assertIsNone(celebration(plain, LIGHT))
        levelled = Outcome(awards={Skill.MIGHT: 10}, bonus_percent=0,
                           skill_level_ups=[(Skill.MIGHT, 2)], character_level_up=3,
                           new_records=["Best day yet"], rarity=Rarity.COMMON, task=None)  # fmt: skip
        headings, lines, fill = celebration(levelled, LIGHT)
        self.assertEqual(headings, ["LEVEL UP", "NEW RECORD"])
        self.assertEqual(lines[1:], ["Might reached level 2", "Best day yet"])
        self.assertEqual(fill, LIGHT.primary)


if __name__ == "__main__":
    unittest.main()
