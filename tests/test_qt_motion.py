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
    from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, Qt
    from PySide6.QtGui import QColor, QEnterEvent, QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMenu, QWidget
    from qt_fakes import qt_app

    from numbergoup.ui_qt import motion
    from numbergoup.ui_qt.rewards import float_awards
    from numbergoup.ui_qt.transitions import (
        Veil,
        WindowFades,
        background,
        changing,
        fade_in,
        fade_out,
        stagger_in,
    )
    from numbergoup.ui_qt.widgets.count_up import CountUp
    from numbergoup.ui_qt.widgets.glide_bar import GlideBar
    from numbergoup.ui_qt.widgets.glow import HOVER, PRESS, Glow
    from numbergoup.ui_qt.widgets.level_badge import LevelBadge
    from numbergoup.ui_qt.widgets.sparks import BIG, SMALL, Sparks, burst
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
        motion.set_level(Motion.FULL)  # whatever an earlier test in this worker left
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
        self.assertIs(motion.system_default("linux"), Motion.FULL)

    def test_a_mac_asks_for_less_motion_with_reduce_motion_on(self) -> None:
        def answer(text: str) -> mock.Mock:
            return mock.Mock(return_value=mock.Mock(stdout=text))

        with mock.patch.object(motion.subprocess, "run", answer("1\n")) as run:
            self.assertIs(motion.system_default("darwin"), Motion.REDUCED)
        self.assertEqual(
            run.call_args.args[0],
            ["/usr/bin/defaults", "read", "com.apple.universalaccess", "reduceMotion"],
        )
        with mock.patch.object(motion.subprocess, "run", answer("0\n")):
            self.assertIs(motion.system_default("darwin"), Motion.FULL)
        unset = mock.Mock(side_effect=motion.subprocess.TimeoutExpired("defaults", 2))
        with mock.patch.object(motion.subprocess, "run", unset):
            self.assertIs(motion.system_default("darwin"), Motion.FULL, "unreadable is Full")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class GlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        motion.set_level(Motion.FULL)  # whatever an earlier test in this worker left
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
class RewardMomentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        motion.set_level(Motion.FULL)  # whatever an earlier test in this worker left
        self.addCleanup(motion.set_level, Motion.FULL)
        self.parent = QWidget()
        self.parent.resize(600, 400)
        self.parent.show()
        self.addCleanup(self.parent.deleteLater)

    def wait_until(self, ready) -> bool:  # type: ignore[no-untyped-def]
        for _ in range(150):
            if ready():
                return True
            QTest.qWait(10)
        return bool(ready())

    def test_sparks_burst_only_at_full_and_then_go(self) -> None:
        for level in (Motion.REDUCED, Motion.OFF):
            motion.set_level(level)
            self.assertIsNone(burst(self.parent, QPoint(300, 200), "#E9B949"))
        motion.set_level(Motion.FULL)
        sparks = burst(self.parent, QPoint(300, 200), "#E9B949")
        assert sparks is not None
        self.assertTrue(sparks.geometry().contains(QPoint(300, 200)), "centred where earned")
        self.assertTrue(sparks.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        gone: list[bool] = []
        sparks.destroyed.connect(lambda: gone.append(True))
        self.assertTrue(self.wait_until(lambda: sparks.progress > 0 or gone))
        self.assertTrue(self.wait_until(lambda: (QApplication.sendPostedEvents(), gone)[1]))

    def test_a_big_burst_reaches_further(self) -> None:
        small = Sparks(self.parent, QPoint(300, 200), "#E9B949", SMALL)
        big = Sparks(self.parent, QPoint(300, 200), "#E9B949", BIG)
        self.assertGreater(big.width(), small.width())

    def test_numbers_count_up_and_show_at_once_when_they_fall_or_animations_are_off(self) -> None:
        label = QLabel()
        count = CountUp(label, lambda n: f"{n} coin")
        count.show(5)
        self.assertEqual(label.text(), "5 coin", "the first number shows at once")
        count.show(105)
        self.assertNotEqual(label.text(), "105 coin", "counting, not there yet")
        self.assertTrue(self.wait_until(lambda: label.text() == "105 coin"))
        count.show(3)
        self.assertEqual(label.text(), "3 coin", "spending shows at once")
        motion.set_level(Motion.OFF)
        count.show(50)
        self.assertEqual(label.text(), "50 coin")

    def test_the_badge_flares_on_a_level_up_unless_animations_are_off(self) -> None:
        badge = LevelBadge(DEFAULT_THEME, parent=self.parent)
        motion.set_level(Motion.OFF)
        badge.flourish()
        QTest.qWait(50)
        self.assertEqual(badge.flare, 0)
        motion.set_level(Motion.REDUCED)
        badge.flourish()
        self.assertTrue(self.wait_until(lambda: badge.flare > 0))
        self.assertTrue(self.wait_until(lambda: badge.flare == 0), "and settles back")


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TransitionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        motion.set_level(Motion.FULL)  # whatever an earlier test in this worker left
        self.addCleanup(motion.set_level, Motion.FULL)
        self.page = QWidget()
        self.page.resize(400, 200)
        self.page.show()
        self.addCleanup(self.page.deleteLater)

    def wait_until(self, ready) -> bool:  # type: ignore[no-untyped-def]
        for _ in range(150):
            if ready():
                return True
            QTest.qWait(10)
        return bool(ready())

    def test_with_animations_off_a_change_just_happens(self) -> None:
        motion.set_level(Motion.OFF)
        with changing(self.page, 1) as cover:
            self.assertIsNone(cover)

    def test_a_forward_page_turn_slides_the_old_look_away_at_full(self) -> None:
        with changing(self.page, 1) as cover:
            assert cover is not None
        self.assertEqual(cover.geometry(), self.page.rect(), "it covers the page at first")
        self.assertTrue(cover.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        # Watch it as it goes: on a busy machine the slide can end (and the cover be
        # deleted) before a later look would see it.
        moved: list[int] = []
        watcher = MoveWatcher(moved)
        cover.installEventFilter(watcher)
        gone: list[bool] = []
        cover.destroyed.connect(lambda: gone.append(True))
        self.assertTrue(self.wait_until(lambda: (QApplication.sendPostedEvents(), gone)[1]))
        self.assertTrue(moved and min(moved) < 0, "slides left")

    def test_at_reduced_the_old_look_fades_without_moving(self) -> None:
        motion.set_level(Motion.REDUCED)
        with changing(self.page, -1) as cover:
            assert cover is not None
        QTest.qWait(80)
        self.assertEqual(cover.x(), 0)

    def test_a_hidden_widget_changes_without_a_cover(self) -> None:
        hidden = QWidget()
        self.addCleanup(hidden.deleteLater)
        with changing(hidden) as cover:
            self.assertIsNone(cover)

    def test_a_failed_change_takes_its_cover_away(self) -> None:
        with self.assertRaises(ValueError), changing(self.page) as cover:
            raise ValueError
        gone: list[bool] = []
        assert cover is not None
        cover.destroyed.connect(lambda: gone.append(True))
        self.assertTrue(self.wait_until(lambda: (QApplication.sendPostedEvents(), gone)[1]))

    def test_windows_fade_in_unless_animations_are_off(self) -> None:
        window = QDialog()
        self.addCleanup(window.deleteLater)
        self.assertIsNotNone(fade_in(window))
        motion.set_level(Motion.OFF)
        self.assertIsNone(fade_in(window))

    def test_only_windows_and_dialogs_fade_in(self) -> None:
        fades = WindowFades()
        self.app.installEventFilter(fades)
        self.addCleanup(self.app.removeEventFilter, fades)
        dialog, menu = QDialog(), QMenu()
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(menu.deleteLater)
        with mock.patch("numbergoup.ui_qt.transitions.fade_in") as fading:
            dialog.show()
            menu.popup(QPoint(10, 10))
        fading.assert_called_once_with(dialog)
        dialog.close()
        menu.close()

    def test_fading_out_then_closing(self) -> None:
        window = QWidget()
        self.addCleanup(window.deleteLater)
        done: list[bool] = []
        self.assertTrue(fade_out(window, lambda: done.append(True)))
        self.assertTrue(self.wait_until(lambda: done))
        motion.set_level(Motion.OFF)
        self.assertFalse(fade_out(window, lambda: done.append(True)), "Off: close at once")

    def test_under_wayland_the_contents_fade_not_the_window(self) -> None:
        # Wayland can't set a window's opacity ("This plugin does not support setting
        # window opacity"), and trying crashed the app on Linux. There a veil in the
        # window's own background fades over its contents instead.
        window = QDialog()
        window.setStyleSheet("QDialog { background: #123456; }")
        window.resize(200, 100)
        window.show()
        self.addCleanup(window.deleteLater)
        veils = lambda: window.findChildren(Veil)
        with mock.patch("numbergoup.ui_qt.display.QGuiApplication") as gui:
            gui.platformName.return_value = "wayland"
            self.assertIsNotNone(fade_in(window))
            veil = veils()[0]
            self.assertEqual(veil.geometry(), window.rect(), "over everything")
            self.assertEqual(background(window).name(), "#123456", "in its background")
            window.resize(300, 150)  # it keeps up as the window grows
            self.assertTrue(self.wait_until(lambda: not veils()), "gone once it's faded")
            done: list[bool] = []
            self.assertTrue(fade_out(window, lambda: done.append(True)))
            self.assertTrue(self.wait_until(lambda: done))
            gui.platformName.return_value = "wayland-egl"
            self.assertIsNotNone(fade_in(window))
        self.assertEqual(window.windowOpacity(), 1.0, "the window itself is never touched")
        motion.set_level(Motion.OFF)
        with mock.patch("numbergoup.ui_qt.display.QGuiApplication") as gui:
            gui.platformName.return_value = "wayland"
            veil_count = len(veils())
            self.assertIsNone(fade_in(window), "Off: nothing fades")
            self.assertEqual(len(veils()), veil_count)

    def test_a_main_window_is_veiled_in_its_pages_colour(self) -> None:
        from PySide6.QtWidgets import QMainWindow

        window = QMainWindow()
        page = QWidget()
        page.setObjectName("page")
        page.setStyleSheet("QWidget#page { background: #654321; }")
        window.setCentralWidget(page)
        self.addCleanup(window.deleteLater)
        self.assertEqual(background(window).name(), "#654321")

    def test_panels_fade_in_one_after_another_and_lose_the_fade_after(self) -> None:
        panels = [QWidget(self.page) for _ in range(3)]
        stagger_in(panels)
        self.assertTrue(all(panel.graphicsEffect() is not None for panel in panels))
        self.assertTrue(self.wait_until(lambda: all(p.graphicsEffect() is None for p in panels)))
        motion.set_level(Motion.OFF)
        stagger_in(panels)
        self.assertTrue(all(panel.graphicsEffect() is None for panel in panels))


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class AnimationSettingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        motion.set_level(Motion.FULL)  # whatever an earlier test in this worker left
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


if "PySide6" in sys.modules:

    class MoveWatcher(QObject):
        """Write down where a widget moves to, as it moves."""

        def __init__(self, moved: list[int]) -> None:
            """Add each new x position to ``moved``."""
            super().__init__()
            self._moved = moved

        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            """Note a move; never stop the event."""
            if event.type() == QEvent.Type.Move and isinstance(watched, QWidget):
                self._moved.append(watched.x())
            return False


if __name__ == "__main__":
    unittest.main()
