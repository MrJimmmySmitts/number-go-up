"""Tests for the forge on screen: the drawing, Brick Breaker's two variants, and their records."""

from __future__ import annotations

import os
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.drawing.brick_look import BACKDROP_SOFTENING, look_of
from numbergoup.drawing.forge import (
    HEAT_WORDS,
    LETTERS,
    block_colour,
    draw,
    draw_bricks,
    header_text,
    heat_colour,
    waiting,
)
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.arcade.variants import CLASSIC
from numbergoup.games.brick_court import SHOWN_BREAK, WALL_TOP
from numbergoup.games.bricks import Bricks
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.forge.blade import Grade
from numbergoup.games.forge.blocks import Kind
from numbergoup.games.forge.commissions import HANDMADE, Commission
from numbergoup.games.forge.game import Forge
from numbergoup.games.forge.modes import FORGE, MODES, boxes_earned, make
from numbergoup.games.forge.stats import SmithStats, for_level
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes.catalogue import BY_KEY, SLOTS, Slot
from numbergoup.palette import DARK, LIGHT
from numbergoup.ui_mobile.arcade.shelf import BRICKS


class Recorder:
    """A sketch that notes what it's asked to draw."""

    def __init__(self, colours: Any = LIGHT) -> None:
        self.colours = colours
        self.marks: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        def mark(*args: Any, **kwargs: Any) -> float:
            self.marks.append((name, args, kwargs))
            return 10.0

        return mark

    def named(self, name: str) -> list[tuple[Any, ...]]:
        return [args for kind, args, _ in self.marks if kind == name]

    def words(self) -> list[str]:
        return [args[2] for args in self.named("text")]


def every_kind(stats: SmithStats | None = None) -> Forge:
    """Return a forge whose wall has one of every kind, the ball served."""
    wall = "".join(kind.char for kind in Kind) + "i"
    game = Forge(1, stats, commissions=[Commission("All", (wall, "iiiiiiii"))])
    game.serve()
    return game


class DrawingTests(unittest.TestCase):
    def test_everything_draws_in_both_themes(self) -> None:
        for colours in (LIGHT, DARK):
            sketch = Recorder(colours)
            draw(sketch, every_kind())  # type: ignore[arg-type]
            words = set(sketch.words())
            self.assertTrue(set(LETTERS.values()) <= words, "a letter on each special block")
            self.assertIn("1. All", words)
            self.assertIn(SmithStats().summary, words, "under the paddle")
            fills = {kw.get("fill") for name, _, kw in sketch.marks if name == "box"}
            for kind in Kind:
                self.assertIn(block_colour(kind, colours), fills, kind.label)
            self.assertEqual(len({block_colour(kind, colours) for kind in Kind}), len(Kind))

    def test_the_lines_above_say_the_blade_so_far(self) -> None:
        game = Forge(1)
        self.assertEqual(
            header_text(game),
            (f"1. {HANDMADE[0].name}", "", "Fine · 50", "Cold", "Quench ×3"),
        )
        game.blades.append(Grade.SUPERIOR)
        game.serve()
        game.away = game.stats.heat_steps * 2
        game.quality = 81.6
        self.assertEqual(
            header_text(game)[1:4], ("Last blade: Superior", "Masterwork · 82", HEAT_WORDS[2])
        )

    def test_the_ball_shows_its_heat(self) -> None:
        game = every_kind()
        for heat in range(len(HEAT_WORDS)):
            game.away = game.stats.heat_steps * heat
            sketch = Recorder()
            draw(sketch, game)  # type: ignore[arg-type]
            ball = [kw for name, _, kw in sketch.marks if name == "circle"][-1]
            self.assertEqual(ball["fill"], heat_colour(heat, LIGHT))
        self.assertEqual(ball["line"], LIGHT.red, "white hot is ringed")

    def test_eye_outlines_where_rust_and_cracks_go(self) -> None:
        def outlined(game: Forge) -> list[tuple[float, float]]:
            sketch = Recorder()
            draw(sketch, game)  # type: ignore[arg-type]
            return [
                (args[0], args[1])
                for name, args, kw in sketch.marks
                if name == "box" and kw.get("line") == LIGHT.amber
            ]

        self.assertEqual(outlined(every_kind()), [])
        sharp = every_kind(SmithStats(eye=2))
        targets = sharp.warnings()
        self.assertEqual(len(outlined(sharp)), len(targets))
        self.assertTrue(all(y >= WALL_TOP for _, y in outlined(sharp)))

    def test_carbon_shows_its_health(self) -> None:
        game = every_kind()
        sketch = Recorder()
        draw(sketch, game)  # type: ignore[arg-type]
        pips = [
            kw for name, _, kw in sketch.marks if name == "circle" and kw.get("fill") == LIGHT.bg
        ]
        self.assertEqual(len(pips), Kind.CARBON.health)

    def test_either_variant_draws_and_waits_to_serve(self) -> None:
        for game in (Bricks(1), Forge(1)):
            sketch = Recorder()
            draw_bricks(sketch, game)  # type: ignore[arg-type]
            self.assertTrue(sketch.named("frame"))
            self.assertTrue(waiting(game))
            game.serve()
            self.assertFalse(waiting(game))


WORN = {slot: next(c for c in BY_KEY.values() if c.slot is slot) for slot in SLOTS[Cabinet.BRICKS]}


def drawn_in_worn(game: Bricks | Forge) -> tuple[Recorder, set[str]]:
    """Draw ``game`` in one of each of Brick Breaker's cosmetics; return the colours used."""
    game.worn = WORN
    sketch = Recorder()
    draw_bricks(sketch, game)  # type: ignore[arg-type]
    used = {
        value
        for _, args, kwargs in sketch.marks
        for value in (*args, *kwargs.values())
        if isinstance(value, str)
    }
    return sketch, used


class LookTests(unittest.TestCase):
    def test_plain_is_the_theme(self) -> None:
        plain = look_of({}, LIGHT)
        self.assertEqual((plain.ball, plain.paddle), (LIGHT.text, LIGHT.primary))
        self.assertIsNone(plain.backdrop or plain.trail or plain.shatter or plain.finish)
        self.assertEqual(plain.block("#123456"), "#123456")

    def test_a_finish_tints_but_keeps_each_kind_apart(self) -> None:
        look = look_of(WORN, DARK)
        tinted = {look.block(block_colour(kind, DARK)) for kind in Kind}
        self.assertEqual(len(tinted), len(Kind))
        self.assertNotIn(block_colour(Kind.ORE, DARK), tinted)
        self.assertNotEqual(look.backdrop, WORN[Slot.BACKDROP].colour, "softened")
        self.assertGreater(BACKDROP_SOFTENING, 0.5)

    def test_both_variants_draw_in_what_is_worn(self) -> None:
        for game in (Forge(1), Bricks(1)):
            with self.subTest(type(game).__name__):
                game.start()
                game.serve()
                for _ in range(2000):
                    game.step()
                    if game.breaks:
                        break
                sketch, used = drawn_in_worn(game)
                for slot in SLOTS[Cabinet.BRICKS]:
                    if slot is not Slot.BLOCKS and slot is not Slot.BACKDROP:
                        self.assertIn(WORN[slot].colour, used, slot.label)
                self.assertIn(look_of(WORN, LIGHT).backdrop, used)
                self.assertTrue(sketch.named("line"), "the trail")

    def test_a_break_shows_for_a_moment(self) -> None:
        game = Forge(1)
        game.start()
        game.serve()
        while not game.breaks:
            game.step()
        first = game.breaks[0]
        for _ in range(SHOWN_BREAK):
            game.step()
        self.assertNotIn(first, game.breaks)


class VariantTests(unittest.TestCase):
    def test_a_box_for_each_blade_fine_or_better(self) -> None:
        game = Forge(1)
        self.assertEqual(boxes_earned(game), 0)
        game.blades += [Grade.SCRAP, Grade.PLAIN, Grade.FINE, Grade.MASTERWORK]
        self.assertEqual(boxes_earned(game), 2)
        self.assertEqual(boxes_earned(Bricks(1)), 0, "the classic earns none")

    def test_either_variant_wears_what_the_player_wears(self) -> None:
        for key in (FORGE, CLASSIC):
            self.assertEqual(make(1, key, Player(1, WORN)).worn, WORN)

    def test_classic_and_forge(self) -> None:
        self.assertEqual([key for key, _ in MODES], [FORGE, CLASSIC], "the forge first")
        made = make(1, FORGE, Player(4))
        assert isinstance(made, Forge)
        self.assertEqual(made.stats, for_level(4), "Might's level gives the smith its stats")
        for key in (FORGE, "", "anything else"):
            self.assertIsInstance(make(1, key), Forge)
        self.assertIsInstance(make(1, CLASSIC, Player(4)), Bricks, "a separate mode")

    def test_both_uis_offer_them(self) -> None:
        from numbergoup.ui_qt.arcade.bricks import SPEC

        for spec in (SPEC, BRICKS):
            with self.subTest(type(spec).__name__):
                self.assertEqual(spec.variants, MODES)
                self.assertIsInstance(spec.make(1, FORGE, Player()), Forge)
                self.assertIs(spec.prizes, boxes_earned)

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
                played("pinball", 5, ""),
            ]
        )
        self.assertEqual(scores.best(Cabinet.BRICKS, CLASSIC), 300)
        self.assertEqual(scores.best(Cabinet.BRICKS, FORGE), 90)
        self.assertEqual(scores.best(Cabinet.PINBALL, ""), 5, "a game without variants keeps none")


if __name__ == "__main__":
    unittest.main()
