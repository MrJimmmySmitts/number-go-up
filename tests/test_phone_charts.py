"""Tests for Records' Charts on the phone: the companion's charts, the tab and a tapped bar.

The charts are drawn on a stand-in page (see ``phone_fakes``): the canvas's shapes and
the words under each chart are read back.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    import flet.canvas as cv
    from phone_fakes import FakeHost, check, find, fire, texts

    from numbergoup.ui_mobile.views.bar_chart import HEIGHT, ChartCard, Plot
    from numbergoup.ui_mobile.views.records_view import RecordsScreen
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.charts import Period
from numbergoup.domain.skills import Skill
from numbergoup.palette import DEFAULT_THEME
from numbergoup.service import charts as keys
from numbergoup.ui_mobile.companion import Companion
from numbergoup.wording import charts as words
from numbergoup.wording.numbers import BESTS, CHARTS, TABS

TODAY = date(2026, 12, 17)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
WIDTH = 328.0


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneChartsTests(unittest.TestCase):
    """A profile made on the phone with one task done today."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.companion = Companion(Path(folder.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.companion.complete(self.companion.today().daily[0].task_id)
        self.host = FakeHost(self.companion)
        self.host.page.width = 360

    def screen(self) -> RecordsScreen:
        screen = RecordsScreen(self.host)  # type: ignore[arg-type]  # a stand-in host
        screen.show_tab(CHARTS)
        return screen

    def test_the_companion_reads_the_desktops_charts(self) -> None:
        charts = self.companion.charts(Period.DAYS)
        self.assertEqual(
            [chart.key for chart in charts],
            [keys.TASKS, keys.XP, keys.STATS, keys.RARITY, keys.WORDS],
            "the Coffers' charts wait until the Coffers are used",
        )
        tasks = charts[0]
        self.assertEqual((len(tasks.buckets), tasks.series[0].values[-1]), (30, 1))
        self.assertEqual(len(self.companion.charts(Period.MONTHS)[0].buckets), 12)

    def test_the_tab_shows_every_chart_under_the_periods(self) -> None:
        screen = self.screen()
        tabs = find(screen.control, ft.SegmentedButton)
        self.assertEqual([segment.value for segment in tabs.segments], list(TABS))
        shown = texts(screen.control)
        for key in (keys.TASKS, keys.XP, keys.STATS, keys.RARITY, keys.WORDS):
            self.assertIn(words.TITLES[key], shown)
        self.assertIn(words.EMPTY[keys.WORDS], shown, "nothing written: it says how")
        self.assertIn(Skill.STRENGTH.short, shown, "a stacked chart has a legend")
        check(screen.control)

    def test_another_period_keeps_the_cards(self) -> None:
        screen = self.screen()
        card = screen.cards[keys.TASKS]
        shapes = list(card.canvas.shapes)
        screen.refresh()  # (a sync, say): nothing changed, nothing new to send
        self.assertIs(screen.cards[keys.TASKS], card)
        self.assertEqual([id(shape) for shape in card.canvas.shapes], [id(s) for s in shapes])
        periods = find(screen.control, ft.SegmentedButton, selected=[Period.DAYS.value])
        periods.selected = [Period.MONTHS.value]
        fire(periods.on_change)
        self.assertEqual((screen.period, len(card.chart.buckets)), (Period.MONTHS, 12))
        self.assertIs(screen.cards[keys.TASKS], card)
        screen.show_tab("no such tab")
        self.assertEqual(screen.tab, BESTS)

    def test_a_tapped_bar_says_whats_in_it(self) -> None:
        chart = self.companion.charts(Period.DAYS)[0]
        card = ChartCard(chart, DEFAULT_THEME, WIDTH)
        card.control.update = mock.Mock()  # type: ignore[method-assign]  # not on a real page
        self.assertEqual(card.tip.value, words.TIPS[keys.TASKS])
        before = list(card.canvas.shapes)
        plot = Plot(chart, WIDTH)
        fire(
            card.bars.on_tap_down,
            SimpleNamespace(local_position=SimpleNamespace(x=plot.left + plot.width - 1, y=50)),
        )
        self.assertEqual(card.picked, 29)
        self.assertEqual(card.tip.value, words.bar_tip(chart, 29))
        self.assertIn("1 tasks", card.tip.value)
        new = [shape for shape in card.canvas.shapes if all(shape is not s for s in before)]
        self.assertEqual(len(new), 1, "only the light behind the bar is sent")
        card.control.update.assert_called_once_with()
        card.tap(plot.left + plot.width - 1, 50)
        self.assertIsNone(card.picked, "tapped again, it goes out")
        self.assertEqual(card.tip.value, words.TIPS[keys.TASKS])
        card.tap(0, 50)  # on the axis's numbers
        card.tap(plot.left + 1, HEIGHT + 10)  # under the labels
        self.assertIsNone(card.picked)
        card.picked = 29
        card.show(self.companion.charts(Period.ALL)[0])  # one bar: the lit one is gone
        self.assertIsNone(card.picked)

    def test_it_draws_again_for_its_own_width(self) -> None:
        chart = self.companion.charts(Period.DAYS)[0]
        card = ChartCard(chart, DEFAULT_THEME, WIDTH)
        card.control.update = mock.Mock()  # type: ignore[method-assign]  # not on a real page
        fire(card.canvas.on_resize, SimpleNamespace(width=WIDTH, height=HEIGHT))
        card.control.update.assert_not_called()
        bar = [s for s in card.canvas.shapes if isinstance(s, cv.Rect)][-1]
        fire(card.canvas.on_resize, SimpleNamespace(width=WIDTH * 2, height=HEIGHT))
        card.control.update.assert_called_once_with()
        wider = [s for s in card.canvas.shapes if isinstance(s, cv.Rect)][-1]
        self.assertGreater(wider.width, bar.width)

    def test_the_canvas_is_given_the_cards_width(self) -> None:
        # A canvas with no width of its own is drawn none wide in a column that doesn't
        # stretch its children (Flutter's CustomPaint): the charts were blank.
        card = ChartCard(self.companion.charts(Period.DAYS)[0], DEFAULT_THEME, WIDTH)
        self.assertIsNone(card.canvas.width)
        self.assertEqual(card.control.horizontal_alignment, ft.CrossAxisAlignment.STRETCH)

    def test_a_page_with_no_width_yet(self) -> None:
        self.host.page.width = None
        screen = self.screen()
        self.assertGreater(Plot(screen.cards[keys.TASKS].chart, 300).width, 0)
        self.assertGreater(len(screen.cards[keys.TASKS].canvas.shapes), 0)


if __name__ == "__main__":
    unittest.main()
