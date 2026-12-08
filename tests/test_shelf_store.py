"""Tests for the Storefront on the shelf: Arcane Supplies, with the app's level.

The game's own rules and drawing are tested in arcane-supplies; these test what the
app brings to it, and that the Storefront's records from before carry on as the
classic's.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcanesupplies.classic.store import Store
from arcanesupplies.modes import MODES
from arcanesupplies.spec import SPEC as SHOP_SPEC
from arcanesupplies.week.game import Week

from numbergoup.games.arcade import variants
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.store import CLASSIC, PHONE, SPEC, WEEK, make, make_tall, shopkeeper_of


class SpecTests(unittest.TestCase):
    def test_it_is_arcane_supplies_in_the_storefronts_cabinet(self) -> None:
        for spec in (SPEC, PHONE):
            self.assertEqual((spec.key, spec.name, spec.icon), ("store", "Arcane Supplies", "🔮"))
            self.assertEqual(spec.variants, MODES)
            self.assertIs(spec.draw, SHOP_SPEC.draw)
            self.assertEqual(spec.prizes(make(1, WEEK)), 0, "no prizes yet")
        self.assertEqual(MODES, ((WEEK, "Week"), (CLASSIC, "Classic")))
        self.assertEqual(CLASSIC, variants.CLASSIC, "the classic's key is the app's")

    def test_the_help_speaks_of_the_characters_level(self) -> None:
        help_text = " ".join(SPEC.touch_help)
        self.assertIn("character's level", help_text)
        self.assertNotIn("Weeks kept raise your level", help_text)

    def test_the_characters_level_is_the_shopkeepers(self) -> None:
        self.assertEqual(shopkeeper_of(Player(6)).level, 6)
        made = make(1, WEEK, Player(5))
        assert isinstance(made, Week)
        self.assertEqual((made.level, len(made.shop.shelves)), (5, 5), "a shelf more at 3 and 5")
        fallback = make(1, "anything else")
        assert isinstance(fallback, Week)
        self.assertEqual(fallback.level, 1, "no player: level 1")
        self.assertIsInstance(make(1, CLASSIC, Player(4)), Store, "the old shop")
        upright = make_tall(1, WEEK, Player(3))
        self.assertGreater(upright.height, upright.width)
        self.assertIsInstance(make_tall(1, CLASSIC), Store)

    def test_the_desktop_has_it_wide_and_the_phone_upright(self) -> None:
        self.assertIs(SHELF[Cabinet.STORE], SPEC)
        self.assertIs(PHONE_SHELF[Cabinet.STORE], PHONE)

    def test_storefront_games_from_before_count_as_the_classic(self) -> None:
        at = datetime(2026, 12, 5, tzinfo=UTC)

        def played(score: int, variant: str) -> Entry:
            data = {"cabinet": "store", "score": score, "variant": variant}
            return Entry(GAME, PLAYED, at, data)

        scores = build([played(80, ""), played(60, CLASSIC), played(900, WEEK)])
        self.assertEqual(scores.best(Cabinet.STORE, CLASSIC), 80, "the old best is Classic's")
        self.assertEqual(scores.best(Cabinet.STORE, WEEK), 900)
        self.assertEqual(scores.best(Cabinet.STORE, ""), 80, "asking with none means Classic")


if __name__ == "__main__":
    unittest.main()
