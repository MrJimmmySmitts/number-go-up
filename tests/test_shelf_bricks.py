"""Tests for The Forge on the shelf (once Brick Breaker): the app's level, cosmetics, prizes.

The forge's own rules and drawing are tested in the-forge; these test what the
app brings to it.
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

from theforge.classic import Bricks
from theforge.drawing.look import look_of
from theforge.forge.blade import Grade
from theforge.forge.game import Forge
from theforge.forge.stats import for_level
from theforge.modes import CLASSIC, FORGE, MODES
from theforge.spec import SPEC as FORGE_SPEC
from theforge.trim import PLAIN

from numbergoup.games.arcade import variants
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes.catalogue import BY_KEY, SLOTS, Slot
from numbergoup.palette import DEFAULT_THEME
from numbergoup.shelf import PHONE_SHELF, SHELF
from numbergoup.shelf.bricks import SPEC, make, smith_of, trim_of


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

    def named(self, name: str) -> list[tuple[Any, ...]]:
        return [args for kind, args, _ in self.marks if kind == name]


WORN = {slot: next(c for c in BY_KEY.values() if c.slot is slot) for slot in SLOTS[Cabinet.BRICKS]}


def colours_used(sketch: Recorder) -> set[str]:
    """Return every colour (any string) ``sketch`` was given."""
    return {
        value
        for _, args, kwargs in sketch.marks
        for value in (*args, *kwargs.values())
        if isinstance(value, str)
    }


class TrimTests(unittest.TestCase):
    def test_nothing_worn_is_the_plain_trim(self) -> None:
        self.assertEqual(trim_of({}), PLAIN)

    def test_each_of_brick_breakers_slots_gives_its_part(self) -> None:
        trim = trim_of(WORN)
        parts = {
            Slot.BALL: trim.ball,
            Slot.PADDLE: trim.paddle,
            Slot.BLOCKS: trim.finish,
            Slot.BACKDROP: trim.backdrop,
            Slot.TRAIL: trim.trail,
            Slot.SHATTER: trim.shatter,
        }
        self.assertEqual(set(parts), set(SLOTS[Cabinet.BRICKS]), "every slot has a part")
        for slot, colour in parts.items():
            self.assertEqual(colour, WORN[slot].colour, slot.label)

    def test_the_smith_is_the_character(self) -> None:
        smith = smith_of(Player(7, WORN))
        self.assertEqual((smith.level, smith.trim), (7, trim_of(WORN)))

    def test_both_variants_draw_in_what_is_worn(self) -> None:
        for key in (FORGE, CLASSIC):
            with self.subTest(key):
                game = make(1, key, Player(1, WORN))
                game.start()
                game.serve()
                for _ in range(2000):
                    game.step()
                    if game.breaks:
                        break
                sketch = Recorder()
                SPEC.draw(sketch, game)  # type: ignore[arg-type]
                used = colours_used(sketch)
                for slot in (Slot.BALL, Slot.PADDLE, Slot.TRAIL, Slot.SHATTER):
                    self.assertIn(WORN[slot].colour, used, slot.label)
                self.assertIn(look_of(trim_of(WORN), DEFAULT_THEME).backdrop, used)


class SpecTests(unittest.TestCase):
    def test_it_is_the_forge_in_brick_breakers_cabinet(self) -> None:
        self.assertEqual((SPEC.key, SPEC.name), (Cabinet.BRICKS.key, Cabinet.BRICKS.label))
        self.assertEqual(SPEC.variants, MODES)
        self.assertIs(SPEC.draw, FORGE_SPEC.draw)
        self.assertEqual(SPEC.controls, FORGE_SPEC.controls)
        self.assertEqual(CLASSIC, variants.CLASSIC, "the classic's key is the app's")

    def test_it_is_called_the_forge_but_keeps_the_old_key(self) -> None:
        self.assertEqual(SPEC.name, "The Forge")
        self.assertEqual(SPEC.key, "bricks", "the scores and prizes noted before stay its")
        self.assertNotIn("brick", Cabinet.BRICKS.blurb.lower())

    def test_the_help_speaks_of_the_character_not_the_forges_own_levels(self) -> None:
        help_text = " ".join(SPEC.touch_help)
        self.assertIn("character's level", help_text)
        self.assertIn("prize box", help_text)
        self.assertNotIn("teaches the smith", help_text)

    def test_the_characters_level_gives_the_smith_its_stats(self) -> None:
        made = make(1, FORGE, Player(4))
        assert isinstance(made, Forge)
        self.assertEqual(made.stats, for_level(4))
        self.assertIsInstance(make(1, FORGE), Forge, "no player: level 1")
        self.assertIsInstance(make(1, CLASSIC, Player(4)), Bricks, "a separate mode")

    def test_a_box_for_each_blade_fine_or_better(self) -> None:
        game = Forge(1)
        self.assertEqual(SPEC.prizes(game), 0)
        game.blades.extend([Grade.SCRAP, Grade.PLAIN, Grade.FINE, Grade.MASTERWORK])
        self.assertEqual(SPEC.prizes(game), 2)
        self.assertEqual(SPEC.prizes(Bricks(1)), 0, "the classic earns none")

    def test_both_uis_offer_it(self) -> None:
        for spec in (SHELF[Cabinet.BRICKS], PHONE_SHELF[Cabinet.BRICKS]):
            with self.subTest(spec.name):
                self.assertIs(spec, SPEC)
                self.assertIsInstance(spec.make(1, FORGE, Player()), Forge)

    def test_brick_breaker_games_from_before_count_as_classic(self) -> None:
        at = datetime(2026, 12, 5, tzinfo=UTC)

        def played(cabinet: str, score: int, variant: str) -> Entry:
            data = {"cabinet": cabinet, "score": score, "variant": variant}
            return Entry(GAME, PLAYED, at, data)

        scores = build(
            [
                played("bricks", 300, ""),
                played("bricks", 200, CLASSIC),
                played("bricks", 90, FORGE),
                played("mines", 5, ""),
            ]
        )
        self.assertEqual(scores.best(Cabinet.BRICKS, CLASSIC), 300)
        self.assertEqual(scores.best(Cabinet.BRICKS, FORGE), 90)
        self.assertEqual(scores.best(Cabinet.MINES, ""), 5, "one with none to begin keeps none")


if __name__ == "__main__":
    unittest.main()
