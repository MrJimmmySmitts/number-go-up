"""Tests for Snake's levels on screen: the drawing, the two variants, and their records."""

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

from numbergoup.drawing.snake_levels import draw, draw_snake, header_text
from numbergoup.drawing.snake_look import look_of
from numbergoup.games.arcade.player import Player
from numbergoup.games.arcade.scores import GAME, PLAYED, build
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.ledger import Entry
from numbergoup.games.prizes.catalogue import BY_KEY, CATALOGUE, Slot
from numbergoup.games.snake import Snake
from numbergoup.games.snake_levels.game import TOP, SnakeLevels
from numbergoup.games.snake_levels.modes import CLASSIC, LEVELS, MODES, boxes_earned, make
from numbergoup.games.snake_levels.rooms import HANDMADE, Goal, Room
from numbergoup.games.snake_levels.stats import for_level
from numbergoup.games.snake_levels.things import Kind, Thing, treasure_crate
from numbergoup.palette import DARK, LIGHT
from numbergoup.ui_mobile.arcade.shelf import SNAKE

ROW = ("",) * 7 + ("    S",) + ("",) * 8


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


def everything() -> SnakeLevels:
    """Return a run in a room holding one of everything, the snake set off."""
    game = SnakeLevels(1, rooms=[Room("All", ROW, Goal.APPLES, apples=5)])
    cells = iter((x, 2) for x in range(0, 24, 2))
    game.things = [Thing(kind, next(cells)) for kind in Kind] + [treasure_crate(next(cells))]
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
            self.assertIn("Level 1: All", letters)
            self.assertIn(SnakeLevels(1).stats.summary, letters, "under the board")

    def test_the_line_above_says_the_goal_so_far(self) -> None:
        game = everything()
        self.assertEqual(header_text(game), ("Level 1: All", "Eat 5 apples: 0 of 5", "Length 6"))
        enemies = SnakeLevels(1, rooms=[HANDMADE[1]])
        self.assertEqual(header_text(enemies)[1], "Beat every enemy: 3 left")
        door = SnakeLevels(1, rooms=[HANDMADE[2]])
        self.assertEqual(header_text(door)[1], "Eat 6 apples, then reach the door: 0 of 6")
        door.door_open = True
        self.assertEqual(header_text(door)[1], "The door is open: reach it")

    def test_a_stall_and_a_crash_are_marked(self) -> None:
        stalled = SnakeLevels(1, rooms=[Room("Wall", (*ROW[:7], "    S#", *ROW[8:]), Goal.APPLES)])
        stalled.apples = [(0, 0)]
        stalled.press(Control.RIGHT)
        for _ in range(stalled.steps_per_move):
            stalled.step()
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
        for game, top in ((Snake(1), 0), (SnakeLevels(1), TOP)):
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
        for game in (Snake(1), SnakeLevels(1)):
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
    def test_classic_and_levels(self) -> None:
        self.assertEqual([key for key, _ in MODES], [CLASSIC, LEVELS])
        self.assertIsInstance(make(1, LEVELS), SnakeLevels)
        worn = {Slot.BODY: BY_KEY["snake.moss"]}
        made = make(1, LEVELS, Player(4, worn))
        assert isinstance(made, SnakeLevels)
        self.assertEqual(made.stats, for_level(4), "Hearth's level gives the snake its stats")
        self.assertEqual(made.worn, worn, "dressed in what's worn")
        for key in (CLASSIC, "", "anything else"):
            classic = make(1, key, Player(4, worn))
            self.assertIsInstance(classic, Snake)
            self.assertEqual(classic.worn, worn)

    def test_a_box_for_each_level_cleared(self) -> None:
        game = make(1, LEVELS)
        assert isinstance(game, SnakeLevels)
        self.assertEqual(boxes_earned(game), 0)
        game.level = 3
        self.assertEqual(boxes_earned(game), 2)
        self.assertEqual(boxes_earned(make(1, CLASSIC)), 0, "Classic earns none")

    def test_both_uis_offer_them(self) -> None:
        from numbergoup.ui_qt.arcade.snake import SPEC

        for spec in (SPEC, SNAKE):
            with self.subTest(type(spec).__name__):
                self.assertEqual(spec.variants, MODES)
                self.assertIsInstance(spec.make(1, LEVELS, Player()), SnakeLevels)

    def test_snake_games_from_before_count_as_classic(self) -> None:
        at = datetime(2026, 12, 5, tzinfo=UTC)

        def played(cabinet: str, score: int, variant: str) -> Entry:
            data = {"cabinet": cabinet, "score": score, "variant": variant}
            return Entry(GAME, PLAYED, at, data)

        scores = build(
            [
                played("snake", 30, ""),
                played("snake", 20, CLASSIC),
                played("snake", 90, LEVELS),
                played("pinball", 5, ""),
            ]
        )
        self.assertEqual(scores.best(Cabinet.SNAKE, CLASSIC), 30)
        self.assertEqual(scores.best(Cabinet.SNAKE, LEVELS), 90)
        self.assertEqual(scores.best(Cabinet.SNAKE, ""), 30, "asking with none means Classic")
        self.assertEqual(scores.best(Cabinet.PINBALL, ""), 5, "a game without variants keeps none")


if __name__ == "__main__":
    unittest.main()
