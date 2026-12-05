"""Tests for the Garden Shed on the phone: its layout, the companion's tending, and the screen.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, find, fire, texts
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from numbergoup.domain.errors import UserError
from numbergoup.drawing.shed.layout import TALL, TOOLS, tool_for
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.shed.crops import Crop
from numbergoup.games.shed.shed import PLANT, STATIONS, Act
from numbergoup.ui_mobile.arcade.shelf import on_phone, phone_spec_for
from numbergoup.ui_mobile.companion import Companion
from numbergoup.vault import ScryptCost

TODAY = date(2026, 12, 5)
START = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)
WIDTH = 360.0  # the stands' width on the test "phone", in pixels


class TallLayoutTests(unittest.TestCase):
    def test_two_to_a_row_with_the_last_in_the_middle(self) -> None:
        self.assertEqual(len(TALL.stands), STATIONS)
        self.assertIsNone(TALL.bench)
        self.assertIsNone(TALL.info)
        first, second, last = TALL.stands[0], TALL.stands[1], TALL.stands[-1]
        self.assertEqual(first.top, second.top)
        self.assertLess(first.left + first.width, second.left, "side by side, apart")
        self.assertAlmostEqual(last.left + last.width / 2, TALL.width / 2)
        for place in TALL.stands:
            self.assertLessEqual(place.left + place.width, TALL.width)
            self.assertLessEqual(place.top + place.height, TALL.height)

    def test_stands_are_found_where_they_are(self) -> None:
        for index, place in enumerate(TALL.stands):
            middle = (place.left + place.width / 2, place.top + place.height / 2)
            self.assertEqual(TALL.stand_at(*middle), index)
        self.assertIsNone(TALL.stand_at(TALL.width / 2, 0.1), "the gap at the top")

    def test_the_shed_is_on_the_phone_with_a_screen_of_its_own(self) -> None:
        self.assertTrue(on_phone(Cabinet.SHED))
        self.assertIsNone(phone_spec_for(Cabinet.SHED))


class ShedTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.companion = Companion(
            Path(self._dir.name), cost=QUICK, clock=lambda: TODAY, now=lambda: self.now
        )
        self.addCleanup(self.companion.lock)
        database, _code = self.companion.store.create("Allo", PASSWORD)
        database.close()
        self.companion.unlock(self.companion.profiles()[0].id, PASSWORD)
        self.changes = 0

        def changed() -> None:
            self.changes += 1

        self.companion.changed = changed


class CompanionShedTests(ShedTestCase):
    def test_tending_is_kept_and_synced(self) -> None:
        self.companion.tend(Act(PLANT, 2, crop=Crop.CARROT))
        self.assertEqual(self.companion.shed().pots[2].crop, Crop.CARROT)
        self.assertEqual(self.changes, 1)
        self.assertEqual(self.companion.tavern().shed.growing, 1)

    def test_a_refusal_says_why(self) -> None:
        water = tool_for("water")
        assert water is not None
        with self.assertRaises(UserError):
            self.companion.tend(water.act(0))
        self.assertEqual(self.changes, 0)


@unittest.skipIf(ft is None, "Flet isn't installed")
class ShedScreenTests(ShedTestCase):
    def setUp(self) -> None:
        super().setUp()
        from numbergoup.ui_mobile.views.shed_view import ShedScreen

        self.host = FakeHost(self.companion)
        self.screen = ShedScreen(self.host)
        self.screen.width = WIDTH

    def tap_stand(self, index: int) -> None:
        place = TALL.stands[index]
        scale = WIDTH / TALL.width
        x, y = (place.left + place.width / 2) * scale, (place.top + place.height / 2) * scale
        touch = SimpleNamespace(local_position=SimpleNamespace(x=x, y=y))
        fire(self.screen.stands.on_tap_up, touch)

    def buttons(self) -> list[Any]:
        rows: list[Any] = self.screen.bench.controls
        return [button for row in rows for button in row.controls]

    def supply(self, key: str) -> None:
        index = next(i for i, tool in enumerate(TOOLS) if tool.key == key)
        fire(self.buttons()[index].on_click)

    def test_it_draws_and_flet_accepts_it(self) -> None:
        check(self.screen.control)
        self.assertTrue(self.screen.canvas.shapes)
        self.assertAlmostEqual(
            float(self.screen.canvas.height or 0), WIDTH / TALL.width * TALL.height
        )
        self.assertEqual(len(self.buttons()), len(TOOLS))
        self.assertIn("Nothing harvested yet", texts(self.screen.control))

    def test_help_pops_up_how_to_tend_it(self) -> None:
        from numbergoup.wording.shed import TAP_CONTROLS

        helper = find(self.screen.control, ft.IconButton, icon=ft.Icons.HELP_OUTLINE)
        fire(helper.on_click)
        dialog = self.host.page.show_dialog.call_args.args[0]
        self.assertEqual(texts(dialog.content), list(TAP_CONTROLS))
        fire(dialog.actions[0].on_click)
        self.host.page.pop_dialog.assert_called_once()

    def test_it_looks_while_up(self) -> None:
        self.screen.start()
        self.host.page.run_task.assert_called_once()
        self.screen.stop()
        self.assertFalse(self.screen.looking)

    def test_supplies_are_picked_up_and_put_down(self) -> None:
        self.supply("water")
        self.assertEqual(self.screen.held.key if self.screen.held else None, "water")
        self.assertTrue(any("Holding: Water" in words for words in texts(self.screen.control)))
        water = next(i for i, tool in enumerate(TOOLS) if tool.key == "water")
        self.assertIsInstance(self.buttons()[water], ft.FilledButton, "what's in hand shows")
        self.supply("water")
        self.assertIsNone(self.screen.held, "a second tap puts it down")

    def test_planting_watering_and_a_refusal(self) -> None:
        self.supply("carrot")
        self.tap_stand(2)
        self.tap_stand(3)
        shed = self.companion.shed()
        self.assertEqual([shed.pots[s].crop for s in (2, 3)], [Crop.CARROT, Crop.CARROT])
        self.assertEqual(self.screen.selected, 3)
        self.assertTrue(any("Stand 4: Carrot" in words for words in texts(self.screen.control)))
        self.supply("water")
        self.tap_stand(0)
        self.assertTrue(any("nothing planted there" in words for words in self.host.toasts))
        check(self.screen.control)

    def test_a_ripe_crop_is_harvested_with_empty_hands(self) -> None:
        self.supply("lettuce")
        self.tap_stand(5)
        self.supply("water")
        self.tap_stand(5)
        self.supply("water")  # put down: empty hands
        self.now += timedelta(hours=Crop.LETTUCE.hours + 0.5)
        self.screen.refresh()
        self.assertTrue(any("Tap it with empty hands" in words
                            for words in texts(self.screen.control)))  # fmt: skip
        self.tap_stand(5)
        self.assertIn("Harvested a lettuce, and two of its seeds.", self.host.toasts)
        self.assertEqual(self.companion.shed().total_harvested, 1)

    def test_the_tavern_plays_the_shed(self) -> None:
        from numbergoup.ui_mobile.views.tavern_view import TavernScreen

        tavern = TavernScreen(self.host)
        tavern.refresh()
        self.assertIn("Nothing planted yet", texts(tavern.control))
        check(tavern.control)


if __name__ == "__main__":
    unittest.main()
