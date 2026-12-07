"""Tests for Snake's open world on screen: the drawing, the two variants, and their records."""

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
from snake_worlds import EMPTY, den, maps, play, put, steps

from numbergoup.drawing.snake_levels import draw, draw_snake, footer_text, header_text
from numbergoup.drawing.snake_look import look_of
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes.catalogue import BY_KEY, CATALOGUE, Slot
from numbergoup.games.snake import Snake
from numbergoup.games.snake_levels.chunks import DEN_KEY
from numbergoup.games.snake_levels.modes import CLASSIC, EXPLORE, MODES, boxes_earned, make
from numbergoup.games.snake_levels.pickups import Food
from numbergoup.games.snake_levels.roam import TOP, Roam
from numbergoup.games.snake_levels.stats import for_level
from numbergoup.games.snake_levels.things import Kind, Thing, treasure_crate
from numbergoup.palette import DARK, LIGHT
from numbergoup.ui_mobile.arcade.shelf import SNAKE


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


def everything() -> Roam:
    """Return a run with one of everything in view, the snake set off."""
    game = Roam(1, maker=maps({DEN_KEY: den("    S  a")}))
    left, top = game.view
    cells = iter((left + x, top + 2) for x in range(0, 24, 2))
    put(game, *[Thing(kind, next(cells)) for kind in Kind], treasure_crate(next(cells)))
    for x, food in enumerate(Food):
        game.add_food((left + 2 * x, top + 4), food)
    game.press(Control.RIGHT)
    return game


class DrawingTests(unittest.TestCase):
    def test_everything_draws_in_both_themes(self) -> None:
        for colours in (LIGHT, DARK):
            sketch = Recorder(colours)
            draw(sketch, everything())  # type: ignore[arg-type]
            self.assertEqual(sketch.named("frame"), [(0, TOP, 24, 16)])
            letters = set(sketch.words())
            self.assertTrue({"b", "B", "m", "r", "V"} <= letters, "a letter on each enemy")
            self.assertIn("Ring 0", letters)
            self.assertIn(Roam(1).stats.summary, letters, "under the view")

    def test_each_pickup_has_a_shape_of_its_own(self) -> None:
        def marks(food: Food) -> list[str]:
            game = Roam(1, maker=maps({DEN_KEY: den("    S")}))
            game.add_food((game.view[0], game.view[1] + 2), food)
            plain, sketch = Recorder(), Recorder()
            draw(plain, Roam(1, maker=maps({DEN_KEY: den("    S")})))  # type: ignore[arg-type]
            draw(sketch, game)  # type: ignore[arg-type]
            return [repr(mark) for mark in sketch.marks if mark not in plain.marks]

        shapes = [marks(food) for food in Food]
        self.assertTrue(all(shapes), "every pickup is drawn")
        self.assertEqual(len({tuple(shape) for shape in shapes}), len(Food), "and differently")

    def test_the_line_under_shows_the_effects_and_their_seconds(self) -> None:
        game = everything()
        self.assertEqual(footer_text(game), game.stats.summary, "Hearth's stats with none on")
        game.effects.start(Food.CHILLI)
        game.effects.start(Food.THIMBLE)
        self.assertEqual(footer_text(game), "Chilli 8s · Thimble 12s, 3 blocks")
        for _ in range(121):
            game.effects.tick()
        self.assertEqual(footer_text(game), "Chilli 7s · Thimble 11s, 3 blocks", "rounded up")
        sketch = Recorder()
        draw(sketch, game)  # type: ignore[arg-type]
        self.assertIn(footer_text(game), sketch.words())

    def test_the_line_above_says_the_ring_and_the_length(self) -> None:
        game = everything()
        self.assertEqual(header_text(game), ("Ring 0", "Furthest ring 0", "Length 6"))
        game.furthest = 3
        self.assertEqual(header_text(game)[1], "Furthest ring 3")

    def test_only_what_is_in_view_is_drawn_where_it_falls(self) -> None:
        game = Roam(1, maker=maps({DEN_KEY: den("    S a"), (3, 0): ("a", *EMPTY[1:])}))
        game.world.chunk((3, 0))
        sketch = Recorder()
        draw(sketch, game)  # type: ignore[arg-type]
        left, top = game.view
        apple = (6 - left + 0.5, TOP + 8 - top + 0.5)
        apples = [args for args in sketch.named("circle") if (args[0].x, args[0].y) == apple]
        self.assertTrue(apples, "the den's apple, placed by the view")
        far = [args for args in sketch.named("circle") if args[0].x > 24]
        self.assertFalse(far, "the far chunk's apple isn't drawn")
        boxes = sketch.named("box")
        self.assertTrue(all(-1 < args[0] < 24 for args in boxes), "nothing off the view")

    def test_a_moving_view_moves_the_things_not_the_chequer(self) -> None:
        game = everything()

        def drawn() -> tuple[list[Any], list[Any]]:
            sketch = Recorder()
            draw(sketch, game)  # type: ignore[arg-type]
            boxes = sketch.named("box")
            return [b for b in boxes if b[2] == 1], [b for b in boxes if b[2] < 1]

        chequer, things = drawn()
        game.view = (game.view[0] + 1, game.view[1])
        chequer_after, things_after = drawn()
        self.assertEqual(chequer_after, chequer)
        self.assertNotEqual(things_after, things)

    def test_an_enemy_moving_leaves_the_order_of_the_rest(self) -> None:
        game = everything()

        def shapes() -> list[Any]:
            sketch = Recorder()
            draw(sketch, game)  # type: ignore[arg-type]
            return sketch.marks

        before = shapes()
        bunny = next(t for t in game.enemies if t.kind is Kind.BUNNY)
        game.relocate(bunny, (bunny.cell[0], bunny.cell[1] + 1))
        after = shapes()
        changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if a != b]
        enemies_from = next(i for i, mark in enumerate(before) if mark[0] == "circle")
        self.assertTrue(changed)
        self.assertTrue(all(i >= enemies_from for i in changed), "only what's drawn after it")

    def test_a_snake_partly_out_of_view_is_drawn_in_runs(self) -> None:
        game = play("    S", speed=4)
        steps(game, 4 * 20)
        game.view = (game.head[0] - 3, game.view[1])  # two of its six cells off the left
        sketch = Recorder()
        draw(sketch, game)  # type: ignore[arg-type]
        body = [args for args in sketch.named("box") if args[2] < 1]  # the cells inset
        self.assertEqual(len(body), 4, "the head and the three cells behind it in view")
        self.assertTrue(all(args[0] >= 0 for args in body))

    def test_a_stall_and_a_crash_are_marked(self) -> None:
        stalled = play("    S#")
        steps(stalled, stalled.steps_per_move)
        self.assertTrue(stalled.stalled)
        sketch = Recorder()
        draw(sketch, stalled)  # type: ignore[arg-type]
        outlined = [kw for name, _, kw in sketch.marks if name == "box" and kw.get("line")]
        self.assertEqual(len(outlined), 2, "the thing it's stalled on, and the head")
        worn = everything()
        worn.lose_cell()
        while not worn.over:
            worn.lose_cell()
        sketch = Recorder()
        draw(sketch, worn)  # type: ignore[arg-type]
        self.assertTrue(any(kw.get("line") == LIGHT.red for _, _, kw in sketch.marks))

    def test_either_variant_draws(self) -> None:
        for game, top in ((Snake(1), 0), (Roam(1), TOP)):
            sketch = Recorder()
            draw_snake(sketch, game)  # type: ignore[arg-type]
            self.assertEqual(sketch.named("frame")[0][1], top)


class LookTests(unittest.TestCase):
    def test_what_is_worn_takes_the_place_of_the_theme(self) -> None:
        plain = look_of({}, LIGHT)
        self.assertEqual(plain.head, LIGHT.primary)
        self.assertEqual(plain.apple, LIGHT.red)
        self.assertIsNone(plain.trail)
        worn = {c.slot: c for c in (BY_KEY["snake.gold"], BY_KEY["snake.slate"])}
        look = look_of(worn, DARK)
        self.assertEqual(look.body, BY_KEY["snake.gold"].colour)
        self.assertNotIn(look.board, (plain.board, BY_KEY["snake.slate"].colour), "softened")

    def test_both_variants_draw_in_what_is_worn(self) -> None:
        worn = {slot: next(c for c in CATALOGUE if c.slot is slot) for slot in Slot}
        for game in (Snake(1), everything()):
            with self.subTest(type(game).__name__):
                game.worn = worn
                sketch = Recorder()
                draw_snake(sketch, game)  # type: ignore[arg-type]
                used = {
                    value
                    for _, args, kwargs in sketch.marks
                    for value in (*args, *kwargs.values())
                    if isinstance(value, str)
                }
                for slot in (Slot.BODY, Slot.HEAD, Slot.APPLE, Slot.TRAIL):
                    self.assertIn(worn[slot].colour, used, slot.label)
                trail = [kw for name, _, kw in sketch.marks if name == "line"]
                self.assertTrue(any(kw.get("colour") == worn[Slot.TRAIL].colour for kw in trail))


class VariantTests(unittest.TestCase):
    def test_the_open_world_first_then_the_classic(self) -> None:
        self.assertEqual(MODES, ((EXPLORE, "Explore"), (CLASSIC, "Classic")))
        self.assertEqual(EXPLORE, "levels", "the levels' key, so their bests carry over")
        self.assertIsInstance(make(1, EXPLORE), Roam)
        self.assertIsInstance(make(1, "anything else"), Roam)
        worn = {Slot.BODY: BY_KEY["snake.moss"]}
        made = make(1, EXPLORE, Player(4, worn))
        assert isinstance(made, Roam)
        self.assertEqual(made.stats, for_level(4), "Hearth's level gives the snake its stats")
        self.assertEqual(made.worn, worn, "dressed in what's worn")
        classic = make(1, CLASSIC, Player(4, worn))
        self.assertIsInstance(classic, Snake)
        self.assertEqual(classic.worn, worn)

    def test_a_box_for_each_new_ring_reached(self) -> None:
        game = make(1, EXPLORE)
        assert isinstance(game, Roam)
        self.assertEqual(boxes_earned(game), 0)
        game.furthest = 3
        self.assertEqual(boxes_earned(game), 3)
        self.assertEqual(boxes_earned(make(1, CLASSIC)), 0, "Classic earns none")

    def test_both_uis_offer_them(self) -> None:
        from numbergoup.ui_qt.arcade.snake import SPEC

        for spec in (SPEC, SNAKE):
            with self.subTest(type(spec).__name__):
                self.assertEqual(spec.variants, MODES)
                self.assertIsInstance(spec.make(1, EXPLORE, Player()), Roam)

    def test_snake_games_from_before_count_as_classic(self) -> None:
        at = datetime(2026, 12, 5, tzinfo=UTC)

        def played(cabinet: str, score: int, variant: str) -> Entry:
            data = {"cabinet": cabinet, "score": score, "variant": variant}
            return Entry(GAME, PLAYED, at, data)

        scores = build(
            [
                played("snake", 30, ""),
                played("snake", 20, CLASSIC),
                played("snake", 90, EXPLORE),
                played("pinball", 5, ""),
            ]
        )
        self.assertEqual(scores.best(Cabinet.SNAKE, CLASSIC), 30)
        self.assertEqual(scores.best(Cabinet.SNAKE, EXPLORE), 90, "Levels' best is Explore's")
        self.assertEqual(scores.best(Cabinet.SNAKE, ""), 30, "asking with none means Classic")
        self.assertEqual(scores.best(Cabinet.PINBALL, ""), 5, "a game without variants keeps none")


if __name__ == "__main__":
    unittest.main()
