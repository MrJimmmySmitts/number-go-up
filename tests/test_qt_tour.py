"""Tests for the spotlight tour of the Town Square, run offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import TYPE_CHECKING

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, QRect, QSize, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present
from sealbox.keys import ScryptCost

from numbergoup.domain.settings import TOUR_SHOWN
from numbergoup.motion import Motion
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.routine import mark_survey_due

if TYPE_CHECKING:
    from numbergoup.ui_qt.tour.tour import SpotlightTour

CHEAP = ScryptCost(n=2**10)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class CardPlaceTests(unittest.TestCase):
    AREA = QRect(0, 0, 1000, 800)
    CARD = QSize(300, 150)

    def place(self, hole: QRect) -> QPoint:
        from numbergoup.ui_qt.tour.spotlight import card_place

        return card_place(hole, self.CARD, self.AREA, 16)

    def test_below_a_part_with_room_under_it(self) -> None:
        point = self.place(QRect(400, 100, 200, 50))
        self.assertGreater(point.y(), 150)
        self.assertEqual(point.x(), 500 - 150)  # centred on the part

    def test_above_a_part_at_the_foot_of_the_window(self) -> None:
        point = self.place(QRect(400, 700, 200, 50))
        self.assertLessEqual(point.y() + self.CARD.height(), 700)

    def test_beside_a_tall_part(self) -> None:
        point = self.place(QRect(50, 50, 300, 700))
        self.assertGreaterEqual(point.x(), 350)

    def test_inside_a_part_too_big_to_go_beside(self) -> None:
        point = self.place(QRect(20, 20, 960, 760))
        self.assertTrue(self.AREA.contains(QRect(point, self.CARD)))

    def test_never_off_the_window(self) -> None:
        point = self.place(QRect(950, 10, 40, 30))  # the top right corner
        self.assertLessEqual(point.x() + self.CARD.width(), self.AREA.right())


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class TourTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt import motion

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after the window has closed
        self.store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        level = motion.level()
        self.addCleanup(motion.set_level, level)

    def open(self, *, new: bool) -> None:
        from numbergoup.ui_qt.app import MainWindow

        database, _ = self.store.create("Jim", "correct horse")
        if new:
            mark_survey_due(database)
        self.book = Book(database)
        self.window = MainWindow(self.book)
        self.window.resize(1440, 900)
        self.window.show()
        self.addCleanup(self.close)
        self.settle()

    def close(self) -> None:
        if self.window.isVisible():
            self.window.close()

    def settle(self, seconds: float = 0.05) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def tour(self) -> SpotlightTour:
        """Return the tour that's on."""
        return present(self.window._tour)

    def status(self) -> str:
        return present(self.window._status).text()

    def start_from_settings(self) -> None:
        present(self.window.title_bar).settings.tour_action.trigger()
        self.settle()

    def lit(self, part: QWidget) -> bool:
        """Return whether the hole is round what shows of ``part``."""
        hole = self.tour().spotlight.hole
        shown = part.visibleRegion().boundingRect()
        return hole.contains(QRect(part.mapTo(self.window, shown.topLeft()), shown.size()))

    # ----- when it starts -----

    def test_finishing_a_new_profiles_survey_starts_the_tour(self) -> None:
        self.open(new=True)
        self.assertFalse(self.window.touring)
        present(self.window.pages).survey.skip_rest()
        self.settle()
        self.assertTrue(self.window.touring)
        self.assertTrue(self.book.setting(TOUR_SHOWN, False))
        self.assertEqual(self.tour().stop.key, "board")

    def test_the_tour_shows_only_once_on_its_own(self) -> None:
        self.open(new=True)
        self.window.offer_tour()
        self.settle()
        QTest.keyClick(self.tour().spotlight, Qt.Key.Key_Escape)
        self.settle()
        self.window.offer_tour()  # a later survey on a new profile, say
        self.settle()
        self.assertFalse(self.window.touring)

    def test_an_old_profile_opens_with_no_tour(self) -> None:
        self.open(new=False)
        self.assertFalse(self.window.touring)

    def test_settings_takes_the_tour_any_time(self) -> None:
        self.open(new=False)
        self.book.set_setting(TOUR_SHOWN, True)
        self.start_from_settings()
        self.assertTrue(self.window.touring)

    def test_the_tour_flag_stays_on_this_device(self) -> None:
        from numbergoup.domain.settings import is_shared

        self.assertFalse(is_shared(TOUR_SHOWN))

    def test_the_tour_goes_back_to_the_panels_from_a_page(self) -> None:
        self.open(new=False)
        self.window.open_calendar()
        self.start_from_settings()
        self.assertFalse(self.window.calendar_open)
        self.assertTrue(self.window.touring)

    # ----- going round -----

    def test_it_stops_at_every_placed_panel_and_the_bar(self) -> None:
        self.open(new=False)
        self.start_from_settings()
        keys = [stop.key for stop, _part in self.window.tour_stops()]
        placed = {placement.kind.key for placement in self.window.layout_shown}
        self.assertTrue(placed <= set(keys))
        self.assertTrue({"coin", "records", "unlock", "settings", "mini"} <= set(keys))
        self.assertEqual(self.tour().count, len(keys))

    def test_next_and_back_move_the_spotlight(self) -> None:
        from numbergoup.ui_qt import motion

        self.open(new=False)
        motion.set_level(Motion.OFF)
        self.start_from_settings()
        tour = self.tour()
        stops = self.window.tour_stops()
        self.assertTrue(self.lit(stops[0][1]))
        tour.card.next.click()
        self.assertEqual(tour.index, 1)
        self.assertTrue(self.lit(stops[1][1]))
        self.assertEqual(tour.card.step.text(), f"2 of {tour.count}")
        QTest.keyClick(tour.spotlight, Qt.Key.Key_Left)
        self.assertEqual(tour.index, 0)
        self.assertFalse(tour.card.back.isVisibleTo(tour.card))  # nothing before the first

    def test_a_panel_below_the_fold_is_scrolled_into_view(self) -> None:
        from numbergoup.ui_qt import motion

        self.open(new=False)
        motion.set_level(Motion.OFF)
        self.window.resize(1000, 600)
        self.settle()
        self.start_from_settings()
        tour = self.tour()
        stops = self.window.tour_stops()
        board = next(i for i, (stop, _part) in enumerate(stops) if stop.key == "quest-board")
        for _step in range(board):
            QTest.keyClick(tour.spotlight, Qt.Key.Key_Right)
        part = stops[board][1]
        self.assertFalse(part.visibleRegion().isEmpty())
        self.assertTrue(self.window.rect().intersects(tour.spotlight.hole))
        self.assertTrue(self.window.rect().contains(tour.card.geometry()))

    def test_done_at_the_last_stop_ends_it(self) -> None:
        self.open(new=False)
        self.start_from_settings()
        tour = self.tour()
        for _step in range(tour.count - 1):
            QTest.keyClick(tour.spotlight, Qt.Key.Key_Return)
        self.assertEqual(tour.card.next.text(), "Done")
        tour.card.next.click()
        self.settle()
        self.assertFalse(self.window.touring)
        self.assertIn("That's the Town Square", self.status())

    def test_it_can_be_skipped_at_any_stop(self) -> None:
        self.open(new=False)
        for stop in (0, 5):
            self.start_from_settings()
            tour = self.tour()
            for _step in range(stop):
                tour.next()
            tour.card.skip.click()
            self.settle()
            self.assertFalse(self.window.touring)
            self.assertIn("Settings", self.status())

    def test_esc_skips_it(self) -> None:
        self.open(new=False)
        self.start_from_settings()
        QTest.keyClick(self.tour().spotlight, Qt.Key.Key_Escape)
        self.settle()
        self.assertFalse(self.window.touring)

    def test_the_spotlight_covers_the_window_and_takes_clicks(self) -> None:
        self.open(new=False)
        self.start_from_settings()
        spotlight = self.tour().spotlight
        self.assertEqual(spotlight.geometry(), self.window.rect())
        mini = present(self.window.title_bar).mini
        centre = mini.mapTo(self.window, mini.rect().center())
        self.assertIs(self.window.childAt(centre), spotlight)

    def test_it_follows_the_window_when_resized(self) -> None:
        self.open(new=False)
        self.start_from_settings()
        self.window.resize(1100, 700)
        self.settle()
        self.assertEqual(self.tour().spotlight.geometry(), self.window.rect())

    # ----- motion -----

    def test_the_hole_glides_at_full_animations(self) -> None:
        from numbergoup.ui_qt import motion

        self.open(new=False)
        motion.set_level(Motion.FULL)
        self.start_from_settings()
        tour = self.tour()
        first = tour.spotlight.hole
        tour.next()
        self.assertEqual(tour.spotlight.hole, first)  # it's only just set off
        self.settle(0.6)
        self.assertNotEqual(tour.spotlight.hole, first)

    def test_the_hole_jumps_at_reduced_animations(self) -> None:
        from numbergoup.ui_qt import motion

        self.open(new=False)
        motion.set_level(Motion.REDUCED)
        self.start_from_settings()
        tour = self.tour()
        stops = self.window.tour_stops()
        tour.next()
        self.assertTrue(self.lit(stops[1][1]))


if __name__ == "__main__":
    unittest.main()
