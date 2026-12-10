"""Tests for Snake on the shelf: Expeditions, with the app's level, cosmetics and prizes.

The game's own rules and drawing are tested in expeditions; these test what the
app brings to it, and that Snake's records from before carry on.
"""

from __future__ import annotations

import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadekit.core import Control
from expeditions.classic import Snake
from expeditions.outfit import PLAIN
from expeditions.spec import SPEC as EXPEDITIONS_SPEC
from expeditions.stats import for_level
from expeditions.wild.expedition import Expedition

from numbergoup.games.arcade import variants
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes.catalogue import BY_KEY, SLOTS, Slot
from numbergoup.palette import DEFAULT_THEME
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.snake import CLASSIC, EXPLORE, MODES, SPEC, make, outfit_of, party_of

WORN = {slot: next(c for c in BY_KEY.values() if c.slot is slot) for slot in SLOTS[Cabinet.SNAKE]}


class Recorder:
    """A sketch that notes what it's asked to draw."""

    def __init__(self, colours: Any = DEFAULT_THEME) -> None:
        self.colours = colours
        self.marks: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        def mark(*args: Any, **kwargs: Any) -> float:
            self.marks.append((name, args, kwargs))
            return 10.0

        return mark


class OutfitTests(unittest.TestCase):
    def test_nothing_worn_is_the_plain_outfit(self) -> None:
        self.assertEqual(outfit_of({}), PLAIN)

    def test_each_of_snakes_slots_gives_its_part(self) -> None:
        outfit = outfit_of(WORN)
        parts = {
            Slot.BODY: outfit.party,
            Slot.HEAD: outfit.leader,
            Slot.APPLE: outfit.rations,
            Slot.BOARD: outfit.ground,
            Slot.TRAIL: outfit.trail,
            Slot.CRASH: outfit.fall,
        }
        self.assertEqual(set(parts), set(SLOTS[Cabinet.SNAKE]), "every slot has a part")
        for slot, colour in parts.items():
            self.assertEqual(colour, WORN[slot].colour, slot.label)

    def test_the_slots_are_named_for_the_party(self) -> None:
        names = [slot.label for slot in SLOTS[Cabinet.SNAKE]]
        self.assertEqual(names, ["Party", "Leader", "Rations", "Ground", "Trail", "Fall"])

    def test_the_party_is_the_character(self) -> None:
        party = party_of(Player(7, WORN))
        self.assertEqual((party.level, party.outfit), (7, outfit_of(WORN)))

    def test_both_variants_draw_in_what_is_worn(self) -> None:
        for key in (EXPLORE, CLASSIC):
            with self.subTest(key):
                game = make(1, key, Player(1, WORN))
                game.press(Control.RIGHT)
                sketch = Recorder()
                SPEC.draw(sketch, game)  # type: ignore[arg-type]
                used = {
                    value
                    for _, args, kwargs in sketch.marks
                    for value in (*args, *kwargs.values())
                    if isinstance(value, str)
                }
                for slot in (Slot.BODY, Slot.HEAD, Slot.TRAIL):
                    self.assertIn(WORN[slot].colour, used, slot.label)


class SpecTests(unittest.TestCase):
    def test_it_is_expeditions_in_snakes_cabinet(self) -> None:
        self.assertEqual((SPEC.key, SPEC.name), ("snake", "Expeditions"))
        self.assertEqual(SPEC.icon, "🧭")
        self.assertEqual(SPEC.variants, MODES)
        self.assertEqual(MODES, ((EXPLORE, "Explore"), (CLASSIC, "Classic")))
        self.assertEqual(EXPLORE, "levels", "the levels' key, so their bests carry over")
        self.assertEqual(CLASSIC, variants.CLASSIC, "the classic's key is the app's")
        self.assertIs(SPEC.draw, EXPEDITIONS_SPEC.draw)
        self.assertEqual(SPEC.controls, EXPEDITIONS_SPEC.controls)

    def test_the_help_speaks_of_the_character_and_the_prizes(self) -> None:
        help_text = " ".join(SPEC.touch_help)
        self.assertIn("character's level", help_text)
        self.assertIn("prize box", help_text)
        self.assertNotIn("Expeditions raise the party's level", help_text)

    def test_the_characters_level_gives_the_party_its_stats(self) -> None:
        made = make(1, EXPLORE, Player(4))
        assert isinstance(made, Expedition)
        self.assertEqual(made.stats, for_level(4))
        self.assertIsInstance(make(1, EXPLORE), Expedition, "no player: level 1")
        self.assertIsInstance(make(1, "anything else"), Expedition)
        self.assertIsInstance(make(1, CLASSIC, Player(4)), Snake, "a separate mode")

    def test_a_box_for_each_new_ring_and_each_chest(self) -> None:
        game = make(1, EXPLORE)
        assert isinstance(game, Expedition)
        self.assertEqual(SPEC.prizes(game), 0)
        game.furthest, game.chests = 3, 1
        self.assertEqual((game.furthest, game.chests), (3, 1))
        self.assertEqual(SPEC.prizes(game), 4)
        self.assertEqual(SPEC.prizes(make(1, CLASSIC)), 0, "the classic earns none")

    def test_both_uis_offer_it(self) -> None:
        for spec in (SHELF[Cabinet.SNAKE], PHONE_SHELF[Cabinet.SNAKE]):
            with self.subTest(spec.name):
                self.assertIs(spec, SPEC)
                self.assertIsInstance(spec.make(1, EXPLORE, Player()), Expedition)

    def test_snake_games_from_before_keep_their_records(self) -> None:
        at = datetime(2026, 12, 5, tzinfo=UTC)

        def played(cabinet: str, score: int, variant: str) -> Entry:
            data = {"cabinet": cabinet, "score": score, "variant": variant}
            return Entry(GAME, PLAYED, at, data)

        scores = build(
            [
                played("snake", 30, ""),
                played("snake", 20, CLASSIC),
                played("snake", 90, EXPLORE),
                played("mines", 5, ""),
            ]
        )
        self.assertEqual(scores.best(Cabinet.SNAKE, CLASSIC), 30)
        self.assertEqual(scores.best(Cabinet.SNAKE, EXPLORE), 90, "Levels' best is Explore's")
        self.assertEqual(scores.best(Cabinet.SNAKE, ""), 30, "asking with none means Classic")
        self.assertEqual(scores.best(Cabinet.MINES, ""), 5, "one with none to begin keeps none")


if __name__ == "__main__":
    unittest.main()
