"""Tests for Pinball on the shelf: Dungeon Delve, with the app's level.

The game's own rules and drawing are tested in dungeon-delve; these test what the
app brings to it, and that Pinball's records from before carry on as the classic's.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dungeondelve.classic import Pinball
from dungeondelve.delve.game import Delve
from dungeondelve.modes import MODES
from dungeondelve.spec import SPEC as DELVE_SPEC

from numbergoup.games.arcade import variants
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.pinball import CLASSIC, DELVE, SPEC, delver_of, make


class SpecTests(unittest.TestCase):
    def test_it_is_dungeon_delve_in_pinballs_cabinet(self) -> None:
        self.assertEqual((SPEC.key, SPEC.name), ("pinball", "Dungeon Delve"))
        self.assertEqual(SPEC.icon, "⚔️")
        self.assertEqual(SPEC.variants, MODES)
        self.assertEqual(MODES, ((DELVE, "Delve"), (CLASSIC, "Classic")))
        self.assertEqual(CLASSIC, variants.CLASSIC, "the classic's key is the app's")
        self.assertIs(SPEC.draw, DELVE_SPEC.draw)
        self.assertEqual((SPEC.keys, SPEC.buttons), (DELVE_SPEC.keys, DELVE_SPEC.buttons))
        self.assertEqual(SPEC.prizes(make(1, DELVE)), 0, "no prizes yet")

    def test_the_help_speaks_of_the_characters_level(self) -> None:
        help_text = " ".join(SPEC.touch_help)
        self.assertIn("character's level", help_text)
        self.assertNotIn("Floors gone down raise your level", help_text)

    def test_the_characters_level_is_the_delvers(self) -> None:
        self.assertEqual(delver_of(Player(6)).level, 6)
        made = make(1, DELVE, Player(8))
        assert isinstance(made, Delve)
        self.assertEqual((made.level, made.balls), (8, 4), "a fourth ball at level 8")
        fallback = make(1, "anything else")
        assert isinstance(fallback, Delve)
        self.assertEqual(fallback.level, 1, "no player: level 1")
        self.assertIsInstance(make(1, CLASSIC, Player(4)), Pinball, "the old table")

    def test_both_uis_offer_it(self) -> None:
        for spec in (SHELF[Cabinet.PINBALL], PHONE_SHELF[Cabinet.PINBALL]):
            with self.subTest(spec.name):
                self.assertIs(spec, SPEC)
                self.assertIsInstance(spec.make(1, DELVE, Player()), Delve)

    def test_pinball_games_from_before_count_as_the_classic(self) -> None:
        at = datetime(2026, 12, 5, tzinfo=UTC)

        def played(score: int, variant: str) -> Entry:
            data = {"cabinet": "pinball", "score": score, "variant": variant}
            return Entry(GAME, PLAYED, at, data)

        scores = build([played(4000, ""), played(2500, CLASSIC), played(9000, DELVE)])
        self.assertEqual(scores.best(Cabinet.PINBALL, CLASSIC), 4000, "the old best is Classic's")
        self.assertEqual(scores.best(Cabinet.PINBALL, DELVE), 9000)
        self.assertEqual(scores.best(Cabinet.PINBALL, ""), 4000, "asking with none means Classic")


if __name__ == "__main__":
    unittest.main()
