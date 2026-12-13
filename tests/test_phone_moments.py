"""The phone's moments: a toast, a pop-up or a dialog, and coins as the Animations level allows."""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, check, texts

    from numbergoup.ui_mobile.companion import Companion
    from numbergoup.ui_mobile.views import moments
    from numbergoup.ui_mobile.views.moments import announce, burst
except ImportError:  # the phone UI is optional
    ft = None  # type: ignore[assignment]

from numbergoup.coin_burst import place
from numbergoup.domain.progress import Outcome
from numbergoup.motion import Motion
from numbergoup.wording.moments import Coins, Showing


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


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneMomentTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.host = FakeHost(Companion(Path(folder.name)))
        self.host.page.overlay = []
        self.host.page.width, self.host.page.height = 400, 800

    def shown(self) -> Any:
        return self.host.page.show_dialog.call_args.args[0]

    def test_a_step_is_a_toast_with_its_sound_and_a_few_coins(self) -> None:
        moment = announce(self.host, outcome(), "Stretch: +15 XP")
        self.assertIs(moment.showing, Showing.INLINE)
        self.assertEqual(self.host.toasts, ["Stretch: +15 XP"])
        self.host.sounds.reward.assert_called_once()
        self.host.page.show_dialog.assert_not_called()
        (layer,) = self.host.page.overlay
        self.assertEqual(len(layer.controls), Coins.FEW)
        self.host.page.run_task.assert_called_once()

    def test_a_record_pops_up_and_goes_by_itself(self) -> None:
        announce(self.host, outcome(new_records=["Most tasks in a day: 9"]), "Run: +15 XP")
        pop_up = self.shown()
        self.assertIsInstance(pop_up, ft.SnackBar)
        self.assertEqual(texts(pop_up), ["NEW RECORD", "Most tasks in a day: 9", "Run: +15 XP"])
        self.assertEqual(pop_up.duration, ft.Duration(seconds=moments.BRIEF_SECONDS))
        self.assertEqual(self.host.toasts, [])
        check(pop_up)

    def test_a_finished_quest_is_a_dialog_until_it_is_closed(self) -> None:
        announce(
            self.host,
            outcome(quest_milestone="quest", milestone_name="Run a 5K"),
            "Last run: +15 XP",
        )
        dialog = self.shown()
        self.assertIsInstance(dialog, ft.AlertDialog)
        self.assertIn("QUEST COMPLETE", texts(dialog))
        self.assertIn("Run a 5K: a trophy for the hall", texts(dialog))
        check(dialog)
        (close,) = dialog.actions
        close.on_click(None)
        self.host.page.pop_dialog.assert_called_once()
        (layer,) = self.host.page.overlay
        self.assertEqual(len(layer.controls), Coins.SHOWER)

    def test_reduced_shows_one_still_coin_and_off_none(self) -> None:
        self.host.motion = Motion.REDUCED
        layer = burst(self.host, Coins.MANY)
        assert layer is not None
        self.assertEqual(len(layer.controls), 1)
        coin: Any = layer.controls[0]
        self.assertIsNone(coin.animate_position, "it doesn't move")
        self.host.motion = Motion.OFF
        self.assertIsNone(burst(self.host, Coins.MANY))
        self.host.motion = Motion.FULL
        self.assertIsNone(burst(self.host, Coins.NONE), "nothing earned, no coins")

    def test_the_coins_rise_then_fall_and_fade_then_go(self) -> None:
        layer = burst(self.host, Coins.FEW)
        assert layer is not None
        _fly, host, flight = self.host.page.run_task.call_args.args
        coins, paths, start = flight.coins, flight.paths, flight.start
        seen: list[list[tuple[float, float, float]]] = []

        def updated() -> None:
            seen.append([(c.left, c.top, c.opacity) for c in coins])

        with (
            mock.patch.object(type(flight.layer), "update", lambda _self: updated()),
            mock.patch.object(moments.asyncio, "sleep", mock.AsyncMock()),
        ):
            asyncio.run(_fly(host, flight))
        peak, landed = seen
        self.assertTrue(all(top < start[1] for _, top, _ in peak), "up first")
        self.assertTrue(all(opacity == 0 for *_, opacity in landed), "faded at the end")
        far = place(paths[0], 1.0, moments.reach(len(paths)))
        self.assertAlmostEqual(landed[0][1], start[1] + far.y)
        self.assertEqual(self.host.page.overlay, [], "taken away once they've landed")


if __name__ == "__main__":
    unittest.main()
