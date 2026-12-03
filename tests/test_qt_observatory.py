"""Tests for the Observatory page and the Taproom's blessings in the Qt main window, offscreen."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_fakes import qt_app
except ImportError:  # the Qt UI is optional
    QApplication = None  # type: ignore[assignment,misc]

from checks import present

from numbergoup.games.observatory import Constellation, Tracing
from numbergoup.games.taproom import Room
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.vault import ScryptCost

if TYPE_CHECKING:
    from numbergoup.ui_qt.games.observatory.page import ObservatoryPage

CHEAP = ScryptCost(n=2**10)
START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


@unittest.skipIf(QApplication is None, "PySide6 isn't installed")
class ObservatoryWindowTests(unittest.TestCase):
    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = qt_app()

    def setUp(self) -> None:
        from numbergoup.ui_qt.app import MainWindow

        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        store = ProfileStore(Path(self._dir.name), cost=CHEAP)
        database, _ = store.create("Jim", "correct horse")
        self.now = START
        self.book = Book(database, now=lambda: self.now)
        self.window = MainWindow(self.book)
        self.window.resize(1900, 1000)
        self.window.show()
        self.app.processEvents()
        self.addCleanup(lambda: self.window.close() if self.window.isVisible() else None)

    def status(self) -> str:
        return present(self.window._status).text()

    def open_observatory(self) -> ObservatoryPage:
        self.window.open_observatory()
        self.assertTrue(self.window.observatory_open)
        return present(self.window.observatory_page)

    def click_star(self, page: ObservatoryPage, star: int) -> None:
        from numbergoup.ui_qt.games.observatory.sky import MARGIN

        x, y = page.sky.stars[star]
        width, height = page.sky.width(), page.sky.height()
        spot = QPoint(
            round(MARGIN + x * (width - 2 * MARGIN)), round(MARGIN + y * (height - 2 * MARGIN))
        )
        QTest.mouseClick(page.sky, Qt.MouseButton.LeftButton, pos=spot)

    def trace_all(self, page: ObservatoryPage) -> None:
        for a, b in present(page.tracing).constellation.lines:
            page.sky.picked = None
            page.sky.click(a)
            page.sky.click(b)

    def test_the_observatory_opens_from_its_room_card_and_esc_goes_back(self) -> None:
        self.window.open_taproom()
        cards = present(self.window.taproom_page).cards
        card = next(c for c in cards if c.room is Room.OBSERVATORY)
        present(card.enter).click()
        self.assertTrue(self.window.observatory_open)
        page = present(self.window.observatory_page)
        QTest.keyClick(page, Qt.Key.Key_Escape)
        self.assertTrue(self.window.taproom_open)
        self.window.close_observatory()  # not showing: nothing happens
        self.assertTrue(self.window.taproom_open)

    def test_the_page_shows_the_sky_spirit_reveals(self) -> None:
        page = self.open_observatory()
        state = self.book.observatory.state()
        self.assertIs(present(page.tracing).constellation, Constellation.TANKARD)
        self.assertIn("0 of 9 constellations charted", page.count.text())
        self.assertIn(f"Spirit level {state.spirit_level}", page.spirit_text.text())
        self.assertIn("charted tonight", page.tonight_text.text())
        self.assertIn("0 of 7 lines", page.lines.text())
        self.assertIn("+0.5 coin an hour", page.blessing.text())
        self.assertIs(page.sketch.constellation, Constellation.TANKARD)
        for item in state.constellations:
            button = page.buttons[item.constellation]
            self.assertEqual(button.isEnabled(), item.hidden is None)
        dragon = page.buttons[Constellation.DRAGON]
        self.assertIn("Hidden", dragon.text())
        self.assertIn("Spirit level 15", dragon.toolTip())
        page.choose(Constellation.DRAGON)  # refused: the Tankard stays
        self.assertIn("Spirit level 15", self.status())
        self.assertIs(present(page.tracing).constellation, Constellation.TANKARD)
        page.buttons[Constellation.LANTERN].click()
        self.assertIs(present(page.tracing).constellation, Constellation.LANTERN)
        self.assertFalse(page.sky.grab().isNull())
        self.assertFalse(page.sketch.grab().isNull())

    def test_clicking_stars_joins_them_and_misses_fade(self) -> None:
        page = self.open_observatory()
        sky = page.sky
        self.assertFalse(page.action.isEnabled(), "nothing to start over yet")
        self.click_star(page, 0)
        self.assertEqual(sky.picked, 0)
        self.click_star(page, 0)  # the picked star again: let go
        self.assertIsNone(sky.picked)
        self.click_star(page, 0)
        self.click_star(page, 1)  # the Tankard's top edge
        self.assertEqual(present(page.tracing).drawn, {(0, 1)})
        self.assertEqual(sky.picked, 1, "the second star stays picked")
        self.click_star(page, 3)  # not one of its lines: fades
        self.assertEqual((sky.missed, sky.picked), ((1, 3), 1))
        self.assertFalse(sky.grab().isNull())  # drawn with the fading line
        QTest.qWait(600)
        self.assertIsNone(sky.missed)
        QTest.mouseClick(sky, Qt.MouseButton.LeftButton, pos=QPoint(1, 1))  # empty sky
        self.assertIsNone(sky.picked)
        QTest.mouseClick(sky, Qt.MouseButton.RightButton, pos=QPoint(1, 1))  # ignored
        self.assertIn("1 of 7 lines", page.lines.text())
        self.assertTrue(page.action.isEnabled())
        QTest.keyClick(page, Qt.Key.Key_Space)  # start over
        self.assertEqual(present(page.tracing).drawn, set())
        self.assertIsNone(sky.picked)

    def test_a_finished_tracing_is_charted_once_a_night(self) -> None:
        page = self.open_observatory()
        self.trace_all(page)
        tracing = present(page.tracing)
        self.assertTrue(tracing.done)
        self.assertIn("Charted! The Tankard is in the star chart", self.status())
        self.assertIn("star chart: +0.5 coin an hour", page.result.text())
        self.assertIn("1 of 9 constellations charted", page.count.text())
        self.assertIn("✓ The Tankard", page.buttons[Constellation.TANKARD].text())
        self.assertIn("tomorrow", page.tonight_text.text())
        self.assertIsNone(page.sky.picked, "nothing left to join")
        page.sky.click(0)  # done: clicks do nothing
        page.join(0, 1)
        self.assertIsNone(page.sky.picked)
        self.assertFalse(page.sky.grab().isNull())  # drawn finished, in bold
        page.start_over()
        self.trace_all(page)
        self.assertIn("just for the calm of it", page.result.text())
        page.choose(Constellation.LANTERN)
        self.trace_all(page)
        self.assertIn("The Lantern can be charted tomorrow", page.result.text())
        self.assertEqual(self.book.observatory.state().charted, 1)
        self.now += timedelta(days=1)
        page.start_over()
        self.trace_all(page)
        self.assertIn("pile up for 1 more hour", page.result.text())
        self.assertEqual(self.book.observatory.state().charted, 2)

    def test_the_taproom_shows_the_blessings(self) -> None:
        self.open_observatory()
        self.window.open_taproom()
        taproom = present(self.window.taproom_page)
        self.assertIn("Upgrades raise it", taproom.rate.text())
        self.book.observatory.chart(_traced(Constellation.TANKARD))
        self.now += timedelta(days=1)
        self.book.observatory.chart(_traced(Constellation.LANTERN))
        taproom.refresh()
        self.assertIn("The stars bless it: +0.5 coin an hour, 1 more hour", taproom.rate.text())
        from numbergoup.ui_qt.games.taproom.look import blessing_text

        state = self.book.taproom.state()
        self.assertEqual(
            blessing_text(replace(state, blessing_hours=2)), "+0.5 coin an hour, 2 more hours"
        )
        self.assertEqual(blessing_text(replace(state, blessing_rate=0.0)), "1 more hour")

    def test_problems_are_reported_and_change_nothing(self) -> None:
        from numbergoup.domain.errors import UserError

        page = self.open_observatory()
        observatory = self.book.observatory
        heading = page.spirit_text.text()
        with (
            mock.patch.object(observatory, "state", side_effect=OSError("disk")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            page.refresh()  # the page keeps what it showed
            self.trace_all(page)  # finished, but the state can't be read: nothing claimed
        self.assertEqual(page.spirit_text.text(), heading)
        self.assertEqual(page.result.text(), "")
        page.start_over()
        with (
            mock.patch.object(observatory, "chart", side_effect=UserError("Cloudy.")),
            mock.patch("numbergoup.ui_qt.app.QApplication.beep"),
        ):
            self.trace_all(page)
        self.assertIn("Cloudy.", self.status())
        self.assertEqual(observatory.state().charted, 0)

    def test_an_empty_page(self) -> None:
        from numbergoup.ui_qt.games.observatory.page import ObservatoryPage

        page = present(self.window.observatory_page)
        self.assertIsNone(page.tracing, "not opened yet")
        self.assertIn("Choose a constellation", page.heading.text())
        page.start_over()  # nothing to start over
        page.join(0, 1)  # nothing being traced
        page.sky.click(0)
        self.assertIsNone(page.sky.picked)
        self.assertFalse(page.sky.grab().isNull())
        self.assertFalse(page.sketch.grab().isNull())
        state = self.book.observatory.state()
        hidden = tuple(replace(c, hidden="Not yet.") for c in state.constellations)
        self.assertIsNone(ObservatoryPage._first(replace(state, constellations=hidden)))


def _traced(constellation: Constellation) -> Tracing:
    tracing = Tracing(constellation)
    for a, b in constellation.lines:
        tracing.join(a, b)
    return tracing


if __name__ == "__main__":
    unittest.main()
