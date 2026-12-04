"""Tests for the small Qt widgets: date picker, rewards, hold orb and holding, anvil.

Painting is checked by rendering each widget offscreen and reading back pixels.
"""

from __future__ import annotations

import os
import random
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
    from PySide6.QtCore import QDate, QEvent, QPoint, Qt
    from PySide6.QtGui import QColor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QWidget
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.games.forge import HIT, MISS, SWEET, Metal, Round
from numbergoup.palette import LIGHT

if TYPE_CHECKING:
    from numbergoup.ui_qt.games.forge.anvil import Anvil
    from numbergoup.ui_qt.widgets.date_picker import DatePicker
    from numbergoup.ui_qt.widgets.hold_orb import HoldOrb

TODAY = date(2026, 12, 3)


def outcome(**changes: object) -> Outcome:
    fields: dict[str, object] = {
        "awards": {Skill.MIGHT: 10},
        "bonus_percent": 0,
        "skill_level_ups": [],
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

        return DatePicker(self.parent, LIGHT, today=TODAY, **options)  # type: ignore[arg-type]

    def test_shows_the_chosen_day_and_shades_highlights(self) -> None:
        from numbergoup.ui_qt.widgets.date_picker import from_qdate, to_qdate

        shaded = date(2026, 12, 1)
        picker = self.picker(selected=shaded, title="Move to", highlights={shaded: LIGHT.green})
        self.assertEqual(from_qdate(picker.calendar.selectedDate()), shaded)
        self.assertEqual(present(picker.findChild(QLabel)).text(), "Move to")
        background = picker.calendar.dateTextFormat(to_qdate(shaded)).background().color()
        self.assertNotEqual(background.name(), QColor(LIGHT.surface).name())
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

        self.assertIsNone(celebrate(self.parent, outcome(), LIGHT))

    def test_a_level_up_toast_then_it_goes(self) -> None:
        from numbergoup.ui_qt import rewards

        with mock.patch.object(rewards, "TOAST_MS", 30):
            toast = rewards.celebrate(self.parent, outcome(character_level_up=3), LIGHT)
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
        headings, lines, fill = celebration(loot, LIGHT)  # type: ignore[misc]
        self.assertEqual((headings, lines), (["LEGENDARY"], ["Run a marathon"]))
        self.assertNotEqual(fill, LIGHT.primary)
        self.assertIsNone(celebration(outcome(rarity=Rarity.LEGENDARY), LIGHT), "no task")

    def test_xp_chips_rise_and_include_a_streak_bonus(self) -> None:
        from numbergoup.ui_qt.rewards import float_awards

        earned = outcome(awards={Skill.MIGHT: 10, Skill.WITS: 5}, bonus_percent=20)
        chips = float_awards(self.parent, QPoint(590, 300), earned, LIGHT)
        texts = [label.text() for label in chips.findChildren(QLabel)]
        self.assertEqual(len(texts), 3)
        self.assertIn("streak +20%", texts)
        self.assertLessEqual(chips.x() + chips.width(), self.parent.width(), "kept inside")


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

        orb = HoldOrb(LIGHT, LIGHT.amber, size=44, parent=self.parent, **options)  # type: ignore[arg-type]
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
        self.assertTrue(close_to(done.pixelColor(8, 22), LIGHT.green), "a green disc")
        orb.set_progress(0.4)
        orb.reset()
        self.assertEqual(orb.progress, 0.0)


class AnvilTests(WidgetTestCase):
    def anvil(self) -> Anvil:
        from numbergoup.ui_qt.games.forge.anvil import Anvil

        anvil = Anvil(LIGHT, self.parent)
        anvil.resize(400, 84)
        anvil.show()
        return anvil

    def test_sweeps_while_a_round_runs_and_rests_when_stopped(self) -> None:
        anvil = self.anvil()
        self.assertFalse(anvil.moving)
        self.assertEqual(anvil.position(), 0.0)
        anvil.start(Round(Metal.IRON, 0.2, random.Random(1)))
        self.assertTrue(anvil.moving)
        QTest.qWait(50)
        moved = anvil.position()
        self.assertGreater(moved, 0.0)
        anvil.stop()
        self.assertFalse(anvil.moving)
        self.assertAlmostEqual(anvil.position(), moved, delta=0.2)
        rested = anvil.position()
        QTest.qWait(30)
        self.assertEqual(anvil.position(), rested, "still")

    def test_the_band_and_a_flash_of_each_score_are_drawn(self) -> None:
        anvil = self.anvil()
        bare = anvil.grab().toImage()
        round_ = Round(Metal.IRON, 0.3, random.Random(2))
        anvil.start(round_)
        anvil.stop()
        with_band = anvil.grab().toImage()
        self.assertNotEqual(bare, with_band)
        centre_x = int(6 + (anvil.width() - 12) * round_.centre)
        self.assertTrue(close_to(with_band.pixelColor(centre_x, 42), LIGHT.amber, 60))
        for score in (MISS, HIT, SWEET):
            anvil.flash(score)
            anvil.grab()  # paints the marker in the score's colour
        from numbergoup.ui_qt.games.forge import anvil as anvil_module

        with mock.patch.object(anvil_module, "FLASH_MS", 10):
            anvil.flash(HIT)
        QTest.qWait(400)  # the flash fades on its own

    def test_a_left_click_strikes(self) -> None:
        anvil = self.anvil()
        strikes: list[bool] = []
        anvil.struck.connect(lambda: strikes.append(True))
        QTest.mouseClick(anvil, Qt.MouseButton.RightButton)
        QTest.mouseClick(anvil, Qt.MouseButton.LeftButton)
        self.assertEqual(strikes, [True])


class Target:
    """Something to hold: a task, its orb and whether it's locked or done."""

    def __init__(self, parent: QWidget, *, locked: str | None = None, done: bool = False) -> None:
        from numbergoup.ui_qt.widgets.hold_orb import HoldOrb

        self.task: Any = SimpleNamespace(title="Do the dishes", rarity=Rarity.COMMON)
        self.state: Any = None
        self.orb = HoldOrb(LIGHT, LIGHT.amber, parent=parent)
        self.locked = locked
        self.done = done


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
            QTest.qWait(40)
        self.assertEqual(self.completed, [target])
        self.assertTrue(target.orb.done)
        self.assertIsNone(self.holds.target)

    def test_locked_or_done_targets_say_why(self) -> None:
        self.holds.begin(Target(self.parent, locked="due Friday"))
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
        QTest.qWait(30)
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
