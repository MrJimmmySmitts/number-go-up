"""The Animations levels on the desktop: bars, reward chips and the Settings choice."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QColor, QEnterEvent, QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    from qt_fakes import qt_app

    from numbergoup.ui_qt import motion
    from numbergoup.ui_qt.rewards import float_awards
    from numbergoup.ui_qt.widgets.glide_bar import GlideBar
    from numbergoup.ui_qt.widgets.glow import HOVER, PRESS, Glow
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from sealbox.keys import ScryptCost

from numbergoup.domain.progress import Outcome
from numbergoup.motion import MOTION_SETTING, Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book

FILL = "#E9B949"
TRACK = "#111827"


def earned() -> Outcome:
    return Outcome(xp=10, coin=1, bonus_percent=0, character_level_up=None, new_records=[])


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class AnimationLevelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        self.addCleanup(motion.set_level, Motion.FULL)
        self.parent = QWidget()
        self.parent.resize(600, 400)
        self.parent.show()
        self.addCleanup(self.parent.deleteLater)

    def filled_end(self, bar: GlideBar) -> bool:
        image = bar.grab().toImage()
        return image.pixelColor(bar.width() - 4, bar.height() // 2) == QColor(FILL)

    def bar(self) -> GlideBar:
        bar = GlideBar(FILL, TRACK, width=150, height=6, parent=self.parent)
        bar.resize(150, 6)
        bar.show()
        return bar

    def test_with_animations_off_a_bar_jumps_to_its_value(self) -> None:
        motion.set_level(Motion.OFF)
        bar = self.bar()
        bar.glide_to(1.0)
        self.assertTrue(self.filled_end(bar))

    def test_with_full_animations_a_bar_glides(self) -> None:
        bar = self.bar()
        bar.glide_to(1.0)
        self.assertFalse(self.filled_end(bar), "not there yet")
        for _ in range(200):
            QTest.qWait(10)
            if self.filled_end(bar):
                break
        self.assertTrue(self.filled_end(bar))

    def test_reward_chips_rise_at_full(self) -> None:
        start = QPoint(100, 300)
        chips = float_awards(self.parent, start, earned(), DEFAULT_THEME)
        for _ in range(100):  # the rise, even on a busy machine
            QTest.qWait(10)
            if chips.y() < start.y():
                break
        self.assertLess(chips.y(), start.y())

    def test_below_full_reward_chips_stay_where_the_task_was(self) -> None:
        start = QPoint(100, 300)
        for level in (Motion.REDUCED, Motion.OFF):
            with self.subTest(level=level.value):
                motion.set_level(level)
                chips = float_awards(self.parent, start, earned(), DEFAULT_THEME)
                QTest.qWait(250)
                self.assertEqual(chips.y(), start.y())
                self.assertTrue(chips.isVisible(), "still shown: the XP is information")
                chips.deleteLater()

    def test_the_system_default_is_full_or_reduced(self) -> None:
        self.assertIn(motion.system_default(), (Motion.FULL, Motion.REDUCED))
        with mock.patch.object(motion.sys, "platform", "linux"):
            self.assertIs(motion.system_default(), Motion.FULL)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class GlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        self.addCleanup(motion.set_level, Motion.FULL)
        self.card = QWidget()
        self.card.resize(240, 100)
        self.card.show()
        self.addCleanup(self.card.deleteLater)

    def send(self, kind: QEvent.Type) -> None:
        here = QPointF(10, 10)
        if kind == QEvent.Type.Enter:
            event: QEvent = QEnterEvent(here, here, here)
        else:
            event = QMouseEvent(
                kind,
                here,
                here,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
        QApplication.sendEvent(self.card, event)

    def test_hover_brightens_and_a_press_more_then_leaving_dims(self) -> None:
        motion.set_level(Motion.OFF)  # instant, so each step can be read at once
        glow = Glow(self.card, "#E9B949", corner=12)
        self.assertEqual(glow.strength, 0)
        self.send(QEvent.Type.Enter)
        self.assertEqual(glow.strength, HOVER)
        self.send(QEvent.Type.MouseButtonPress)
        self.assertEqual(glow.strength, PRESS)
        self.send(QEvent.Type.MouseButtonRelease)
        self.assertEqual(glow.strength, HOVER)
        QApplication.sendEvent(self.card, QEvent(QEvent.Type.Leave))
        self.assertEqual(glow.strength, 0)

    def test_a_rare_card_glows_at_rest_and_never_dims_below_it(self) -> None:
        motion.set_level(Motion.OFF)
        glow = Glow(self.card, "#E9B949", corner=12, rest=0.5)
        self.assertEqual(glow.strength, 0.5)
        QApplication.sendEvent(self.card, QEvent(QEvent.Type.Leave))
        self.assertEqual(glow.strength, 0.5)

    def test_the_glow_fades_in_when_animations_are_on(self) -> None:
        for level in (Motion.FULL, Motion.REDUCED):  # light changing isn't movement
            with self.subTest(level=level.value):
                motion.set_level(level)
                glow = Glow(self.card, "#E9B949", corner=12)
                self.send(QEvent.Type.Enter)
                self.assertLess(glow.strength, HOVER, "not there at once")
                for _ in range(100):
                    QTest.qWait(10)
                    if glow.strength == HOVER:
                        break
                self.assertEqual(glow.strength, HOVER)
                glow.deleteLater()

    def test_the_glow_covers_its_card_and_lets_presses_through(self) -> None:
        glow = Glow(self.card, "#E9B949", corner=12)
        self.card.resize(300, 120)
        self.assertEqual(glow.geometry(), self.card.rect())
        self.assertTrue(glow.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class AnimationSettingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        self.addCleanup(motion.set_level, Motion.FULL)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = ProfileStore(Path(folder.name), cost=ScryptCost(n=2**10))
        database, _ = store.create("Jim", "correct horse")
        self.book = Book(database)

    def window(self):  # type: ignore[no-untyped-def]
        from numbergoup.ui_qt.app import MainWindow

        window = MainWindow(self.book)
        window.show()
        self.app.processEvents()
        self.addCleanup(window.close)
        return window

    def test_settings_choice_is_used_at_once_and_kept(self) -> None:
        window = self.window()
        animations = window.title_bar.settings.motion
        animations.actions[Motion.OFF].trigger()
        self.assertIs(motion.level(), Motion.OFF)
        self.assertEqual(self.book.setting(MOTION_SETTING, ""), "off")
        self.assertTrue(animations.actions[Motion.OFF].isChecked())
        self.assertFalse(animations.actions[Motion.FULL].isChecked())
        motion.set_level(Motion.FULL)
        self.window()
        self.assertIs(motion.level(), Motion.OFF, "a new window reads the stored choice")

    def test_without_a_choice_the_system_decides(self) -> None:
        with mock.patch.object(motion, "system_default", return_value=Motion.REDUCED):
            self.window()
            self.assertIs(motion.level(), Motion.REDUCED)

    def test_a_damaged_stored_choice_falls_back_to_the_system(self) -> None:
        self.book.set_setting(MOTION_SETTING, {"level": "off"})
        with mock.patch.object(motion, "system_default", return_value=Motion.FULL):
            self.window()
            self.assertIs(motion.level(), Motion.FULL)


if __name__ == "__main__":
    unittest.main()
