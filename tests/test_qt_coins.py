"""The desktop's coin bursts and toasts: as many coins as the moment, at each Animations level."""

from __future__ import annotations

import os
import sys
import unittest
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QColor
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QWidget
    from qt_fakes import qt_app

    from numbergoup.ui_qt import motion
    from numbergoup.ui_qt.pictures import picture_pixmap, show_coins, with_coins
    from numbergoup.ui_qt.rewards import TOAST_MS, Toast, celebrate
    from numbergoup.ui_qt.widgets.coins import CoinBurst, burst_coins
    from numbergoup.ui_qt.widgets.pill import Pill
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from numbergoup.domain.progress import Outcome
from numbergoup.motion import Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.pictures import COIN, MAGICAL_LOCK
from numbergoup.wording.coin import COIN as COIN_SIGN
from numbergoup.wording.coin import coin_text
from numbergoup.wording.moments import Coins


def outcome(**changes: object) -> Outcome:
    fields: dict[str, object] = {
        "xp": 15,
        "coin": 0,
        "bonus_percent": 0,
        "character_level_up": None,
        "new_records": [],
    }
    fields.update(changes)
    return Outcome(**fields)  # type: ignore[arg-type]


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class CoinBurstTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        motion.set_level(Motion.FULL)  # whatever an earlier test in this worker left
        self.addCleanup(motion.set_level, Motion.FULL)
        self.parent = QWidget()
        self.parent.resize(800, 600)
        self.parent.show()
        self.addCleanup(self.parent.deleteLater)

    def wait_until(self, ready: Callable[[], object]) -> bool:
        for _ in range(200):
            QApplication.sendPostedEvents()
            if ready():
                return True
            QTest.qWait(10)
        return bool(ready())

    def test_the_pictures_load(self) -> None:
        for name, size in ((COIN, 32), (MAGICAL_LOCK, 64)):
            picture = picture_pixmap(name)
            self.assertEqual((picture.width(), picture.height()), (size, size))

    def test_a_coin_sign_shows_as_the_coin_picture(self) -> None:
        label = QLabel()
        show_coins(label, f"Fish & chips: +{coin_text(4)}")
        self.assertEqual(label.textFormat(), Qt.TextFormat.RichText)
        self.assertIn("<img", label.text())
        self.assertIn("coin.png", label.text())
        self.assertIn("Fish &amp; chips", label.text(), "words stay words")
        self.assertNotIn(COIN_SIGN, label.text())
        self.assertNotIn("<img", with_coins("<b>no coin</b>", 12).replace("&lt;", ""))

    def test_a_pill_with_coin_shows_the_picture_and_one_without_stays_plain(self) -> None:
        coin = Pill(coin_text(4), "#000000", "#FFFFFF")
        self.assertIn("<img", coin.text())
        self.assertGreater(coin.minimumWidth(), 0)
        xp = Pill("+15 XP", "#000000", "#FFFFFF")
        self.assertEqual((xp.text(), xp.textFormat()), ("+15 XP", Qt.TextFormat.PlainText))

    def test_at_full_the_coins_burst_from_where_it_was_earned_then_go(self) -> None:
        coins = burst_coins(self.parent, QPoint(400, 300), Coins.MANY)
        assert coins is not None
        self.assertEqual(coins.count, Coins.MANY)
        self.assertFalse(coins.still)
        self.assertTrue(coins.geometry().contains(QPoint(400, 300)), "bursts from the spot")
        self.assertTrue(coins.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        gone: list[bool] = []
        coins.destroyed.connect(lambda: gone.append(True))
        self.assertTrue(self.wait_until(lambda: gone or coins.progress > 0))
        self.assertTrue(self.wait_until(lambda: gone), "gone once the coins have landed")

    def test_the_coins_are_drawn(self) -> None:
        coins = CoinBurst(self.parent, QPoint(400, 300), Coins.FEW)
        self.wait_until(lambda: 0.1 < coins.progress < 0.5)
        image = coins.grab().toImage()
        lit = sum(
            image.pixelColor(x, y).alpha() > 0
            for x in range(0, image.width(), 2)
            for y in range(0, image.height(), 2)
        )
        self.assertGreater(lit, 0, "some coin shows mid-flight")
        self.assertIsInstance(image.pixelColor(0, 0), QColor)

    def test_reduced_shows_one_still_coin_and_off_none(self) -> None:
        motion.set_level(Motion.REDUCED)
        coin = burst_coins(self.parent, QPoint(400, 300), Coins.SHOWER)
        assert coin is not None
        self.assertTrue(coin.still)
        self.assertEqual(coin.count, 1)
        motion.set_level(Motion.OFF)
        self.assertIsNone(burst_coins(self.parent, QPoint(400, 300), Coins.SHOWER))

    def test_nothing_earned_bursts_nothing(self) -> None:
        self.assertIsNone(burst_coins(self.parent, QPoint(400, 300), Coins.NONE))

    def test_a_shower_is_wider_than_a_few(self) -> None:
        few = CoinBurst(self.parent, QPoint(400, 300), Coins.FEW)
        shower = CoinBurst(self.parent, QPoint(400, 300), Coins.SHOWER)
        self.assertGreater(shower.width(), few.width())


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ToastTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = qt_app()
        self.parent = QWidget()
        self.parent.resize(800, 600)
        self.parent.show()
        self.addCleanup(self.parent.deleteLater)

    def test_a_quest_step_has_no_toast(self) -> None:
        self.assertIsNone(celebrate(self.parent, outcome(), DEFAULT_THEME))

    def test_a_milestone_toast_goes_by_itself(self) -> None:
        toast = celebrate(
            self.parent, outcome(quest_milestone="stage", milestone_name="M1"), DEFAULT_THEME
        )
        assert isinstance(toast, Toast)
        self.assertFalse(toast.lasting)
        self.assertTrue(toast.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        gone: list[bool] = []
        toast.destroyed.connect(lambda: gone.append(True))
        # It fades out after TOAST_MS; a slow machine may take longer to get to it.
        QTest.qWait(TOAST_MS + 100)
        for _ in range(50):  # at most 5 s more
            QApplication.sendPostedEvents()
            if gone:
                break
            QTest.qWait(100)
        self.assertTrue(gone)

    def test_a_finished_quest_stays_until_it_is_clicked(self) -> None:
        toast = celebrate(
            self.parent, outcome(quest_milestone="quest", milestone_name="Run a 5K"), DEFAULT_THEME
        )
        assert isinstance(toast, Toast)
        self.assertTrue(toast.lasting)
        gone: list[bool] = []
        toast.destroyed.connect(lambda: gone.append(True))
        QTest.qWait(TOAST_MS + 100)
        QApplication.sendPostedEvents()
        self.assertFalse(gone, "still there after a brief toast would have gone")
        QTest.mouseClick(toast, Qt.MouseButton.LeftButton)
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertTrue(gone)


if __name__ == "__main__":
    unittest.main()
