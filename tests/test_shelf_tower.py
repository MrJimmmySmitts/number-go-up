"""Tests for The Princess' Tower on the shelf: the game of its own, with the app's level.

The game's own rules and drawing are tested in the-princess-tower; these test what
the app brings to it.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from princesstower.embed import SPEC as TOWER_SPEC
from princesstower.embed import VARIANTS, Siege

from numbergoup.games.arcade import scores
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.tower import PHONE, SPEC, make, make_upright, princess_of


class SpecTests(unittest.TestCase):
    def test_it_is_the_game_in_its_cabinet(self) -> None:
        for spec in (SPEC, PHONE):
            self.assertEqual(
                (spec.key, spec.name, spec.icon), ("tower", "The Princess' Tower", "🏰")
            )
            self.assertEqual(spec.variants, VARIANTS)
            self.assertIs(spec.draw, TOWER_SPEC.draw)
            self.assertEqual(spec.prizes(make(1, "moat")), 0, "no prizes yet")
        self.assertIs(SHELF[Cabinet.TOWER], SPEC)
        self.assertIs(PHONE_SHELF[Cabinet.TOWER], PHONE)
        self.assertEqual(scores.variant_of(Cabinet.TOWER, ""), "", "no games from before")

    def test_the_help_speaks_of_the_characters_level(self) -> None:
        help_text = " ".join(SPEC.touch_help)
        self.assertIn("character's level", help_text)
        self.assertNotIn("Your level", help_text)

    def test_the_characters_level_is_the_princess_s(self) -> None:
        self.assertEqual(princess_of(Player(6)).level, 6)
        game = make(1, "garden", Player(5))
        self.assertIsInstance(game, Siege)
        self.assertEqual(game.ground.key, "garden")
        self.assertEqual(len(game.princess.roost), 5, "Storm and Hoard have hatched")
        self.assertEqual(make(1, "moat").princess.level, 1, "no player: level 1")
        upright = make_upright(1, "switchback", Player(3))
        self.assertTrue(upright.layout.upright)
        self.assertEqual(len(upright.princess.roost), 4)


if __name__ == "__main__":
    unittest.main()
