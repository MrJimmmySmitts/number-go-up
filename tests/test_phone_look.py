"""The phone's look: its theme and Animations, the Theme screen, and rows answering a press."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find, fire
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost

from numbergoup.domain.rarity import Rarity
from numbergoup.motion import MOTION_SETTING, Motion
from numbergoup.palette import (
    BACKGROUND_SETTING,
    DEFAULT_THEME,
    Background,
    Highlight,
    theme,
)
from numbergoup.pocket.today import TodayTask
from numbergoup.service.book import Book
from numbergoup.shelf.locks_controls import LocksControls
from numbergoup.ui_mobile.companion import Companion

TODAY = date(2026, 12, 3)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


@unittest.skipIf(ft is None, "Flet isn't installed")
class LookTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.companion = Companion(Path(folder.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)

    def open(self) -> None:
        self.companion.create("Allo", PASSWORD)

    def test_before_a_profile_opens_the_phone_looks_its_default(self) -> None:
        self.assertEqual(self.companion.colours(), DEFAULT_THEME)
        self.assertIs(self.companion.motion(), Motion.FULL)

    def test_a_chosen_theme_and_animations_are_kept(self) -> None:
        self.open()
        self.companion.set_theme(Background.VIOLET, Highlight.ARCANE)
        self.companion.set_motion(Motion.REDUCED)
        self.companion.lock()
        self.companion.unlock(self.companion.profiles()[0].id, PASSWORD)
        self.assertEqual(self.companion.colours(), theme(Background.VIOLET, Highlight.ARCANE))
        self.assertIs(self.companion.motion(), Motion.REDUCED)

    def test_damaged_settings_read_as_the_defaults(self) -> None:
        self.open()
        profile = self.companion.profiles()[0].id
        self.companion.lock()
        book = Book(self.companion.store.unlock(profile, PASSWORD))  # plant bad settings
        book.set_setting(BACKGROUND_SETTING, ["midnight'; DROP TABLE settings"])
        book.set_setting(MOTION_SETTING, {"level": "off"})
        book.close()
        self.companion.unlock(profile, PASSWORD)
        self.assertEqual(self.companion.colours(), DEFAULT_THEME)
        self.assertIs(self.companion.motion(), Motion.FULL)


@unittest.skipIf(ft is None, "Flet isn't installed")
class ThemeScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.companion = Companion(Path(folder.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        self.host = FakeHost(self.companion)

    def test_five_taps_on_the_heading_show_the_button_that_replays_the_locks_tour(self) -> None:
        from numbergoup.ui_mobile.views.theme_view import REPLAY, TAPS, theme_screen

        screen = theme_screen(self.host)
        replay = find(screen, ft.OutlinedButton, content=REPLAY)
        heading = next(
            control
            for control in _all(screen)
            if isinstance(control, ft.Container)
            and isinstance(control.content, ft.Text)
            and control.content.value == "Theme"
        )
        for _tap in range(TAPS - 1):
            fire(heading.on_click)
        self.assertFalse(replay.visible, "nothing says it's there")
        fire(heading.on_click)
        self.assertTrue(replay.visible)
        fire(replay.on_click)
        self.assertEqual(self.host.shown[-1], ("game", "mines", "tour"))

    def test_tapping_a_swatch_or_a_level_keeps_it_and_redraws(self) -> None:
        from numbergoup.ui_mobile.views.theme_view import theme_screen

        screen = theme_screen(self.host)
        swatches = [control for control in _all(screen) if isinstance(control, ft.GestureDetector)]
        self.assertEqual(len(swatches), len(Background) + len(Highlight))
        fire(swatches[2].on_tap)  # the third background, Deep violet
        self.assertEqual(self.companion.colours(), theme(Background.VIOLET, Highlight.GOLD))
        fire(swatches[len(Background) + 4].on_tap)  # the fifth highlight, Ember
        self.assertEqual(self.host.shown[-1], ("theme",))
        group = find(screen, ft.RadioGroup)
        fire(group.on_change, SimpleNamespace(control=SimpleNamespace(value="off")))
        self.assertIs(self.companion.motion(), Motion.OFF)

    def test_magical_locks_controls_are_picked_here_and_kept(self) -> None:
        from numbergoup.ui_mobile.views.theme_view import theme_screen

        group = next(
            control
            for control in _all(theme_screen(self.host))
            if isinstance(control, ft.RadioGroup) and control.value == "standard"
        )
        fire(group.on_change, SimpleNamespace(control=SimpleNamespace(value="hold")))
        self.assertIs(self.companion.locks_controls(), LocksControls.HOLD)
        self.assertEqual(self.host.shown[-1], ("theme",))


@unittest.skipIf(ft is None, "Flet isn't installed")
class PressFeedbackTests(unittest.TestCase):
    def row(self, rarity: Rarity = Rarity.COMMON, motion: Motion = Motion.FULL) -> Any:
        from numbergoup.ui_mobile.views.hold import hold_row

        item = TodayTask(1, "Run", rarity, 10, 0, False)
        page = mock.MagicMock()
        row = hold_row(page, item, DEFAULT_THEME, print, print, motion=motion)
        row.content.update = mock.Mock()  # type: ignore[method-assign,union-attr]  # no page
        return row

    def test_a_pressed_row_lights_up_and_sinks_at_full(self) -> None:
        row = self.row()
        fire(row.on_tap_down)
        self.assertNotEqual(row.content.border.top.color, DEFAULT_THEME.border)
        self.assertLess(row.content.scale, 1)
        fire(row.on_tap_up)
        self.assertEqual(row.content.border.top.color, DEFAULT_THEME.border)
        self.assertEqual(row.content.scale, 1)

    def test_below_full_a_pressed_row_lights_up_without_moving(self) -> None:
        for motion in (Motion.REDUCED, Motion.OFF):
            row = self.row(motion=motion)
            fire(row.on_tap_down)
            self.assertNotEqual(row.content.border.top.color, DEFAULT_THEME.border)
            self.assertEqual(row.content.scale, 1)
        self.assertIsNone(self.row(motion=Motion.OFF).content.animate_scale)

    def test_only_epic_and_legendary_rows_glow(self) -> None:
        self.assertIsNone(self.row(Rarity.RARE).content.shadow)
        self.assertIsNotNone(self.row(Rarity.EPIC).content.shadow)
        self.assertIsNotNone(self.row(Rarity.LEGENDARY).content.shadow)


def _all(node: object) -> list[object]:
    found = [node]
    for name in ("content", "controls"):
        child = getattr(node, name, None)
        for each in child if isinstance(child, list) else [child] if child is not None else []:
            if hasattr(each, "__dict__"):
                found += _all(each)
    return found


if __name__ == "__main__":
    unittest.main()
