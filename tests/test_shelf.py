"""Tests for the shelf: one spec per built game, read by both UIs (no toolkit)."""

from __future__ import annotations

import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf import (
    OWN_PAGES,
    PHONE_SHELF,
    SHELF,
    built,
    cabinet_of,
    phone_spec_for,
    spec_for,
)
from numbergoup.wording.arcade import GAME_ICONS


class ShelfTests(unittest.TestCase):
    def test_every_game_is_built_once_on_both(self) -> None:
        self.assertEqual(set(SHELF) | OWN_PAGES, set(Cabinet))
        self.assertEqual(set(PHONE_SHELF), set(SHELF))
        self.assertTrue(all(built(cabinet) for cabinet in Cabinet))
        self.assertIsNone(spec_for(Cabinet.SHED), "the Greenhouse has a page of its own")
        self.assertIsNone(phone_spec_for(Cabinet.SHED))

    def test_a_spec_is_named_from_its_cabinet(self) -> None:
        for cabinet, spec in SHELF.items():
            with self.subTest(cabinet.key):
                self.assertEqual((spec.key, spec.name), (cabinet.key, cabinet.label))
                self.assertEqual(spec.icon, GAME_ICONS[cabinet])
                self.assertEqual(spec.timed, cabinet.timed)
                self.assertIs(cabinet_of(spec), cabinet)
                self.assertTrue(spec.controls, "the desktop says how to play")
                self.assertTrue(spec.touch_help, "and so does the phone's help")

    def test_the_phone_plays_the_same_games_with_three_upright(self) -> None:
        for cabinet in Cabinet.SNAKE, Cabinet.MINES, Cabinet.BRICKS, Cabinet.PINBALL:
            self.assertIs(PHONE_SHELF[cabinet], SHELF[cabinet])
        for cabinet in Cabinet.STORE, Cabinet.TOWER, Cabinet.FORTUNE:
            with self.subTest(cabinet.key):
                wide = SHELF[cabinet].make(1, "", Player())
                upright = PHONE_SHELF[cabinet].make(1, "", Player())
                self.assertLess(wide.height, wide.width)
                self.assertGreater(upright.height, upright.width)
                self.assertNotEqual(PHONE_SHELF[cabinet].banner_at, SHELF[cabinet].banner_at)

    def test_every_key_is_one_the_keyboard_has(self) -> None:
        named = {"Left", "Right", "Up", "Down", "Return", "Enter", "Slash", "Backspace"}
        for spec in SHELF.values():
            for key in spec.keys:
                self.assertTrue(key in named or (len(key) == 1 and key.isupper()), key)

    def test_a_spec_from_elsewhere_has_no_cabinet(self) -> None:
        stranger = replace(SHELF[Cabinet.SNAKE], key="tetris")
        with self.assertRaises(KeyError):
            cabinet_of(stranger)


if __name__ == "__main__":
    unittest.main()
