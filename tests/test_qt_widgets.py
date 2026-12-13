"""Tests for the small Qt widgets: date picker, rewards, hold orb and holding, anvil.

Painting is checked by rendering each widget offscreen and reading back pixels.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QDate, QEvent, QPoint
    from PySide6.QtGui import QColor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QWidget
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.palette import DEFAULT_THEME
from numbergoup.wording.coin import coin_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.widgets.date_picker import DatePicker
    from numbergoup.ui_qt.widgets.hold_orb import HoldOrb

TODAY = date(2026, 12, 3)


def outcome(**changes: object) -> Outcome:
    fields: dict[str, object] = {
        "xp": 10,
        "coin": 1,
        "bonus_percent": 0,
        "character_level_up": None,
        "new_records": [],
        "rarity": Rarity.COMMON,
        "task": None,
    }
    fields.update(changes)
    return Outcome(**fields)  # type: ignore[arg-type]


def close_to(colour: QColor, expected: str, slack: int = 40) -> bool:
    want = QColor(expected)
    mine = (colour.red(), colour.green(), colour.blue())
    theirs = (want.red(), want.green(), want.blue())
    return all(abs(a - b) <= slack for a, b in zip(mine, theirs, strict=True))


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class WidgetTestCase(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        self.parent = QWidget()
        self.parent.resize(600, 400)
        self.parent.show()
        self.addCleanup(self.parent.deleteLater)


class DatePickerTests(WidgetTestCase):
    def picker(self, **options: object) -> DatePicker:
        from numbergoup.ui_qt.widgets.date_picker import DatePicker

        return DatePicker(self.parent, DEFAULT_THEME, today=TODAY, **options)  # type: ignore[arg-type]

    def test_shows_the_chosen_day_and_shades_highlights(self) -> None:
        from numbergoup.ui_qt.widgets.date_picker import from_qdate, to_qdate

        shaded = date(2026, 12, 1)
        marks = {shaded: DEFAULT_THEME.green}
        picker = self.picker(selected=shaded, title="Move to", highlights=marks)
        self.assertEqual(from_qdate(picker.calendar.selectedDate()), shaded)
        self.assertEqual(present(picker.findChild(QLabel)).text(), "Move to")
        background = picker.calendar.dateTextFormat(to_qdate(shaded)).background().color()
        self.assertNotEqual(background.name(), QColor(DEFAULT_THEME.surface).name())
        today = picker.calendar.dateTextFormat(to_qdate(TODAY))
        self.assertEqual(today.fontWeight(), 700)

    def test_a_click_picks_and_closes(self) -> None:
        from numbergoup.ui_qt.widgets.date_picker import to_qdate

        picker = self.picker(selected=None)
        self.assertEqual(picker.calendar.selectedDate(), to_qdate(TODAY), "today when unset")

        def choose() -> int:
            picker.calendar.clicked.emit(QDate(2026, 12, 25))
            return 1

        with mock.patch.object(picker, "exec", side_effect=choose):
            self.assertEqual(picker.ask(QPoint(10, 10)), date(2026, 12, 25))
        self.assertEqual(picker.pos(), QPoint(10, 10))

    def test_closing_without_a_pick(self) -> None:
        picker = self.picker(selected=None)
        with mock.patch.object(picker, "exec", return_value=0):
            self.assertIsNone(picker.ask(QPoint(0, 0)))


class RewardTests(WidgetTestCase):
    def test_nothing_to_celebrate_shows_no_toast(self) -> None:
        from numbergoup.ui_qt.rewards import celebrate

        self.assertIsNone(celebrate(self.parent, outcome(), DEFAULT_THEME))

    def test_a_level_up_toast_then_it_goes(self) -> None:
        from numbergoup.ui_qt import rewards

        with mock.patch.object(rewards, "TOAST_MS", 30):
            toast = rewards.celebrate(self.parent, outcome(character_level_up=3), DEFAULT_THEME)
            assert toast is not None
            texts = [label.text() for label in toast.findChildren(QLabel)]
            self.assertEqual(texts[0], "LEVEL UP")
            self.assertTrue(texts[1].startswith("You are now level 3"))
            self.assertTrue(toast.isVisible())
            destroyed: list[bool] = []
            toast.destroyed.connect(lambda: destroyed.append(True))
            for _ in range(100):  # up to a second: the 30 ms timer, then its deferred delete
                QTest.qWait(10)
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                if destroyed:
                    break
        self.assertEqual(destroyed, [True])

    def test_rare_loot_leads_the_toast_in_its_colour(self) -> None:
        from numbergoup.ui_qt.rewards import celebration

        task = SimpleNamespace(title="Run a marathon")
        loot = outcome(rarity=Rarity.LEGENDARY, task=task)
        headings, lines, fill = celebration(loot, DEFAULT_THEME)  # type: ignore[misc]
        self.assertEqual((headings, lines), (["LEGENDARY"], ["Run a marathon"]))
        self.assertNotEqual(fill, DEFAULT_THEME.primary)
        self.assertIsNone(celebration(outcome(rarity=Rarity.LEGENDARY), DEFAULT_THEME), "no task")

    def test_xp_and_coin_chips_rise_with_a_streak_bonus(self) -> None:
        from numbergoup.ui_qt.rewards import float_awards
        from numbergoup.ui_qt.widgets.pill import Pill

        earned = outcome(xp=12, coin=1, bonus_percent=20)
        chips = float_awards(self.parent, QPoint(590, 300), earned, DEFAULT_THEME)
        texts = [label.words for label in chips.findChildren(Pill)]
        self.assertEqual(texts[:2], ["+12 XP", f"+{coin_text(1)}"])
        self.assertIn("streak +20%", texts)
        self.assertFalse(any("STR" in text for text in texts), "no stats")
        self.assertLessEqual(chips.x() + chips.width(), self.parent.width(), "kept inside")

    def test_a_critical_a_combo_and_the_first_of_the_day_show_on_the_chips(self) -> None:
        from numbergoup.ui_qt.rewards import COMBO_SHOWN, float_awards
        from numbergoup.ui_qt.widgets.pill import Pill

        earned = outcome(coin=2, critical=True, first_today=True)
        chips = float_awards(self.parent, QPoint(10, 300), earned, DEFAULT_THEME, COMBO_SHOWN)
        texts = [label.words for label in chips.findChildren(Pill)]
        self.assertIn(f"+{coin_text(2)}  ×2", texts)
        self.assertIn(f"combo ×{COMBO_SHOWN}", texts)
        self.assertIn("first of the day", texts)
        short = float_awards(self.parent, QPoint(10, 300), outcome(), DEFAULT_THEME, 2)
        self.assertFalse(any("combo" in label.text() for label in short.findChildren(QLabel)))

    def test_a_critical_and_a_cleared_board_are_celebrated(self) -> None:
        from numbergoup.ui_qt.rewards import celebration

        found = celebration(outcome(coin=2, critical=True, board_cleared=True), DEFAULT_THEME)
        assert found is not None
        headings, lines, _fill = found
        self.assertEqual(headings, ["BOARD CLEARED", "CRITICAL"])
        self.assertIn(f"Double coin: {coin_text(2)}", lines)

    def test_a_milestone_and_a_finished_quest_are_celebrated(self) -> None:
        from numbergoup.ui_qt.rewards import celebration

        chapter = outcome(quest_milestone="stage", milestone_name="M0 Groundwork")
        self.assertEqual(
            celebration(chapter, DEFAULT_THEME)[:2],  # type: ignore[index]
            (["MILESTONE REACHED"], ["M0 Groundwork"]),
        )
        quest = outcome(quest_milestone="quest", milestone_name="Launch", prize_box="The Forge")
        found = celebration(quest, DEFAULT_THEME)
        assert found is not None
        self.assertEqual(found[0], ["QUEST COMPLETE"])
        self.assertEqual(
            found[1],
            ["Launch: a trophy for the hall", "A prize box for The Forge waits in Side Quests"],
        )
        self.assertIsNone(celebration(outcome(quest_milestone=None), DEFAULT_THEME))

    def test_the_flash_shows_only_at_full_animations(self) -> None:
        from numbergoup.motion import Motion
        from numbergoup.ui_qt import motion
        from numbergoup.ui_qt.rewards import flash

        before = motion.level()
        self.addCleanup(motion.set_level, before)
        motion.set_level(Motion.FULL)
        veil = flash(self.parent, DEFAULT_THEME.primary)
        assert veil is not None
        self.assertEqual(veil.geometry(), self.parent.rect())
        motion.set_level(Motion.REDUCED)
        self.assertIsNone(flash(self.parent, DEFAULT_THEME.primary))


class PageDotsTests(WidgetTestCase):
    def test_dots_for_a_few_pages_a_count_for_many(self) -> None:
        from numbergoup.ui_qt.gallery.dots import MOST_DOTS, PageDots

        dots = PageDots(self.parent)
        dots.show_pages(1, 0)
        self.assertEqual((dots.dots, dots.count.isVisibleTo(dots)), ([], False), "one page")
        dots.show_pages(4, 2)
        self.assertEqual(len(dots.dots), 4)
        self.assertEqual([d.property("current") for d in dots.dots], [False, False, True, False])
        chosen: list[int] = []
        dots.chosen.connect(chosen.append)
        dots.dots[3].click()
        self.assertEqual(chosen, [3])
        dots.show_pages(MOST_DOTS + 4, 2)
        self.assertEqual(dots.dots, [])
        self.assertTrue(dots.count.isVisibleTo(dots))
        self.assertEqual(dots.count.text(), f"3 / {MOST_DOTS + 4}")
        dots.show_pages(2, 0)
        self.assertEqual((len(dots.dots), dots.count.isVisibleTo(dots)), (2, False))


class HoldOrbTests(WidgetTestCase):
    def orb(self, **options: object) -> HoldOrb:
        from numbergoup.ui_qt.widgets.hold_orb import HoldOrb

        orb = HoldOrb(DEFAULT_THEME, DEFAULT_THEME.amber, size=44, parent=self.parent, **options)  # type: ignore[arg-type]
        orb.show()
        return orb

    def test_filling_then_done_then_reset(self) -> None:
        orb = self.orb()
        orb.set_hover(True)
        orb.set_progress(1.5)
        self.assertEqual(orb.progress, 1.0, "never past full")
        filled = orb.grab().toImage()
        orb.set_progress(-1)
        self.assertEqual(orb.progress, 0.0)
        empty = orb.grab().toImage()
        self.assertNotEqual(filled, empty)
        orb.set_progress(0.5)
        orb.set_done()
        self.assertEqual((orb.done, orb.progress), (True, 0.0))
        done = orb.grab().toImage()
        self.assertTrue(close_to(done.pixelColor(8, 22), DEFAULT_THEME.green), "a green disc")
        orb.set_progress(0.4)
        orb.reset()
        self.assertEqual(orb.progress, 0.0)


class Target:
    """Something to hold: a task, its orb and whether it's locked or done."""

    def __init__(self, parent: QWidget, *, locked: str | None = None, done: bool = False) -> None:
        from numbergoup.ui_qt.widgets.hold_orb import HoldOrb

        self.task: Any = SimpleNamespace(title="Do the dishes", rarity=Rarity.COMMON)
        self.state: Any = None
        self.orb = HoldOrb(DEFAULT_THEME, DEFAULT_THEME.amber, parent=parent)
        self.locked = locked
        self.done = done
        self.late: str | None = None


class HoldControllerTests(WidgetTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_qt.hold import HoldController

        self.said: list[str] = []
        self.completed: list[object] = []
        self.sounds = mock.Mock()
        self.holds = HoldController(
            self.parent,
            self.sounds,
            lambda text, **_: self.said.append(text),
            self.completed.append,
        )

    def test_a_full_hold_completes_once(self) -> None:
        from numbergoup.ui_qt import hold

        target = Target(self.parent)
        self.holds.begin(target)
        self.assertIs(self.holds.target, target)
        self.holds.begin(Target(self.parent))  # one hold at a time
        self.assertIs(self.holds.target, target)
        self.sounds.play.assert_called_once_with("charge_common")
        later = mock.Mock(monotonic=mock.Mock(return_value=10**9))
        with mock.patch.object(hold, "time", later):
            for _ in range(200):  # the next tick, however busy the machine (up to 2 s)
                QTest.qWait(10)
                if self.completed:
                    break
            QTest.qWait(40)  # and a few more ticks, to show it completes only once
        self.assertEqual(self.completed, [target])
        self.assertTrue(target.orb.done)
        self.assertIsNone(self.holds.target)

    def test_locked_or_done_targets_say_why(self) -> None:
        self.holds.begin(Target(self.parent, locked="is due Friday"))
        self.holds.begin(Target(self.parent, done=True))
        self.assertEqual(self.said[0], "Do the dishes is due Friday.")
        self.assertIn("Already done today", self.said[1])
        self.assertIsNone(self.holds.target)

    def test_letting_go_early_or_quietly(self) -> None:
        target = Target(self.parent)
        self.holds.end(target)  # not holding it: nothing to say
        self.holds.begin(target)
        self.holds.end(target, quiet=True)
        self.assertEqual(self.said, [])
        self.holds.begin(target)
        self.holds.end(target)
        self.assertIn("Keep holding", self.said[0])
        self.assertEqual(target.orb.progress, 0.0)
        self.sounds.stop.assert_called()

    def test_a_card_rebuilt_mid_hold_stops_it(self) -> None:
        import shiboken6

        target = Target(self.parent)
        self.holds.begin(target)
        shiboken6.delete(target.orb)
        # The next tick notices; wait for it rather than a fixed time (slow under load).
        for _ in range(100):
            if self.holds.target is None:
                break
            QTest.qWait(10)
        self.assertIsNone(self.holds.target)
        self.assertFalse(self.holds.cancel(target))
        self.assertEqual(self.completed, [])

    def test_a_deleted_orb_is_left_alone_when_cancelling(self) -> None:
        import shiboken6

        target = Target(self.parent)
        self.holds.begin(target)
        shiboken6.delete(target.orb)
        self.assertTrue(self.holds.cancel(target))

    def test_closing_cancels_any_hold(self) -> None:
        self.holds.cancel_all()  # nothing held: fine
        self.holds.begin(Target(self.parent))
        self.holds.cancel_all()
        self.assertIsNone(self.holds.target)
        self.holds._tick()  # a late tick does nothing
        self.assertEqual(self.completed, [])


if __name__ == "__main__":
    unittest.main()
