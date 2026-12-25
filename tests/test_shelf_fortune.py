"""Tests for The Fortune Teller on the shelf: the game of its own, with the app's level.

The game's own rules, deals and drawing are tested in the-fortune-teller; these test what
the app brings to it.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardkit.cards import Card, Suit
from fortuneteller.drawing import shades
from fortuneteller.embed import SPEC as FORTUNE_SPEC
from fortuneteller.embed import VARIANTS, Reading

from numbergoup.design import contrast
from numbergoup.games.arcade import scores
from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.palette import THEMES
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.fortune import PHONE, SPEC, make, make_upright, teller_of


class SpecTests(unittest.TestCase):
    def test_it_is_the_game_in_its_cabinet(self) -> None:
        for spec in (SPEC, PHONE):
            self.assertEqual(
                (spec.key, spec.name, spec.icon), ("fortune", "The Fortune Teller", "🃏")
            )
            self.assertTrue(spec.timed, "its record is the fastest win")
            self.assertTrue(spec.drags)
            self.assertEqual(spec.variants, VARIANTS)
            self.assertIs(spec.draw, FORTUNE_SPEC.draw)
            self.assertEqual(spec.prizes(make(1, "klondike")), 0, "no prizes")
        self.assertIs(SHELF[Cabinet.FORTUNE], SPEC)
        self.assertIs(PHONE_SHELF[Cabinet.FORTUNE], PHONE)
        self.assertEqual(scores.variant_of(Cabinet.FORTUNE, ""), "", "no games from before")

    def test_records_are_kept_under_these_keys(self) -> None:
        keys = [key for key, _name in SPEC.variants]
        self.assertEqual(keys, ["klondike", "klondike3", "freecell"])

    def test_the_help_speaks_of_the_characters_level(self) -> None:
        help_text = " ".join(SPEC.touch_help)
        self.assertIn("character's level", help_text)
        self.assertNotIn("Your level", help_text)

    def test_the_characters_level_opens_card_backs_and_changes_no_deal(self) -> None:
        new, old = make(1, "freecell", Player(1)), make(1, "freecell", Player(20))
        self.assertIsInstance(new, Reading)
        self.assertEqual((len(new.teller.backs), len(old.teller.backs)), (1, 6))
        self.assertEqual(new.table, old.table)
        self.assertEqual(make(1, "").teller.level, 1, "no player: level 1")
        self.assertTrue(make_upright(1, "klondike3", Player(3)).layout.upright)

    def test_a_stored_back_plays_only_if_its_a_real_one_and_open(self) -> None:
        def back(level: int, stored: object) -> str:
            return teller_of(level, stored, lambda _key: None).picked.key

        self.assertEqual(back(4, "sun"), "sun")
        self.assertEqual(back(3, "sun"), "stars", "not open yet")
        for hostile in ("", None, 7, ["sun"], {"sun": 1}, "sun'; DROP TABLE settings"):
            self.assertEqual(back(20, hostile), "stars")

    def test_the_cards_read_in_every_theme(self) -> None:
        for name, palette in THEMES.items():
            face = shades.face(palette)
            for suit in Suit:
                with self.subTest(str(name), suit=suit.value):
                    ink = shades.ink(Card(9, suit), palette)
                    self.assertGreaterEqual(contrast(ink, face), 4.5)


if __name__ == "__main__":
    unittest.main()
