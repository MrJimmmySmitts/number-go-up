"""Tests for Snake's open world: the chunks, the world and the run."""

from __future__ import annotations

import os
import random
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadekit.core import Control, Phase, replay
from snake_worlds import EMPTY, START_ROW, den, maps, tap

from numbergoup.games.snake import COLUMNS, ROWS
from numbergoup.games.snake_levels.chunks import (
    DEN_KEY,
    VACUUM_FROM,
    Chunk,
    ChunkKey,
    all_reachable,
    chunk_of,
    generate,
    make_chunk,
    ring_of,
)
from numbergoup.games.snake_levels.maps import DEN, SIZE, read_map
from numbergoup.games.snake_levels.pickups import Food
from numbergoup.games.snake_levels.roam import (
    FASTEST_PACE,
    RING_POINTS,
    START_LENGTH,
    START_PACE,
    Roam,
)
from numbergoup.games.snake_levels.stats import for_level
from numbergoup.games.snake_levels.things import Kind, Thing
from numbergoup.games.snake_levels.view import (
    MARGIN_ACROSS,
    MARGIN_DOWN,
    centred,
    follow,
    in_view,
)
from numbergoup.games.snake_levels.world import World


def play(row: str, more: dict[ChunkKey, tuple[str, ...]] | None = None) -> Roam:
    """Return a run at its real pace, in an empty world but for the den's ``row``, set off."""
    game = Roam(1, maker=maps({DEN_KEY: den(row), **(more or {})}))
    tap(game, Control.RIGHT)
    return game


def moves(game: Roam, count: int) -> None:
    for _ in range(count):
        for _ in range(game.steps_per_move):
            game.step()


def kinds(chunk: Chunk) -> list[tuple[tuple[int, int], Kind]]:
    return sorted((cell, thing.kind) for cell, thing in chunk.things.items())


class ChunkTests(unittest.TestCase):
    def test_where_a_cell_is(self) -> None:
        self.assertEqual(chunk_of((0, 0)), (0, 0))
        self.assertEqual(chunk_of((15, 15)), (0, 0))
        self.assertEqual(chunk_of((16, 0)), (1, 0))
        self.assertEqual(chunk_of((-1, -1)), (-1, -1))
        self.assertEqual(chunk_of((-16, 0)), (-1, 0))
        self.assertEqual(chunk_of((-17, 31)), (-2, 1))

    def test_rings_count_out_from_the_den(self) -> None:
        self.assertEqual(ring_of(DEN_KEY), 0)
        self.assertEqual(ring_of((2, -3)), 3)
        self.assertEqual(ring_of((-4, 1)), 4)

    def test_the_den_is_calm(self) -> None:
        chunk = make_chunk(1, DEN_KEY)
        self.assertEqual(chunk.start, (7, 8))
        self.assertFalse([thing for thing in chunk.things.values() if thing.kind.enemy])
        self.assertTrue(chunk.food)
        self.assertEqual(kinds(chunk), kinds(make_chunk(99, DEN_KEY)), "the same every run")

    def test_a_chunk_repeats_from_its_seed_and_place(self) -> None:
        first, again = make_chunk(5, (3, -2)), make_chunk(5, (3, -2))
        self.assertEqual(kinds(first), kinds(again))
        self.assertEqual(first.food, again.food)
        self.assertEqual(
            [t.way for _, t in sorted(first.things.items())],
            [t.way for _, t in sorted(again.things.items())],
        )
        self.assertTrue(all(cell[0] >= 3 * SIZE and cell[1] < -SIZE for cell in first.food))
        others = [kinds(make_chunk(seed, (3, -2))) for seed in range(6, 10)]
        self.assertTrue(any(other != kinds(first) for other in others), "seeds differ")

    def test_every_chunk_has_an_open_edge_and_no_cell_cut_off(self) -> None:
        for seed in range(30):
            for ring in range(1, 10):
                rows = generate(ring, random.Random(seed))
                padded = [row.ljust(SIZE) for row in rows]
                edge = padded[0] + padded[-1] + "".join(row[0] + row[-1] for row in padded)
                self.assertNotIn(Kind.STONE.char, edge, (seed, ring))
                self.assertTrue(all_reachable(rows), (seed, ring))

    def test_a_sealed_pocket_is_seen(self) -> None:
        rows = ("", " ###", " # #", " ###", *("",) * (SIZE - 4))
        self.assertFalse(all_reachable(rows))
        self.assertTrue(all_reachable(EMPTY))

    def test_further_out_is_harder(self) -> None:
        def cast(ring: int) -> list[Kind]:
            found = []
            for seed in range(200):
                read = read_map(generate(ring, random.Random(seed)), (0, 0))
                found += [thing.kind for thing in read.things if thing.kind.enemy]
            return found

        def apples(ring: int) -> int:
            return sum(
                list(read_map(generate(ring, random.Random(seed)), (0, 0)).food.values()).count(
                    Food.APPLE
                )
                for seed in range(200)
            )

        self.assertEqual(set(cast(1)), {Kind.BUNNY})
        self.assertNotIn(Kind.MOUSE, cast(2))
        self.assertIn(Kind.MOUSE, cast(3))
        self.assertNotIn(Kind.VACUUM, cast(VACUUM_FROM - 1))
        self.assertIn(Kind.VACUUM, cast(VACUUM_FROM + 2))
        self.assertGreater(len(cast(8)), 2 * len(cast(1)))
        self.assertLess(apples(8), apples(1))

    def test_a_bad_map_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            read_map(("",) * (SIZE - 1), (0, 0))
        with self.assertRaises(ValueError):
            read_map(("x" * (SIZE + 1), *EMPTY[1:]), (0, 0))
        with self.assertRaises(ValueError):
            read_map(("  ?", *EMPTY[1:]), (0, 0))
        with self.assertRaises(ValueError):
            read_map(("S  S", *EMPTY[1:]), (0, 0))

    def test_the_den_map_reads_where_it_is_put(self) -> None:
        read = read_map(DEN, (SIZE, -SIZE))
        self.assertEqual(read.start, (SIZE + 7, -SIZE + 8))


class WorldTests(unittest.TestCase):
    def test_a_chunk_is_made_once_and_keeps_its_changes(self) -> None:
        world = World(3)
        chunk = world.chunk((2, 1))
        self.assertIs(world.chunk((2, 1)), chunk)
        for food in list(chunk.food):
            world.take_food(food)
            self.assertIsNone(world.food_at(food))
        self.assertFalse(world.chunk((2, 1)).food, "eaten food doesn't grow back")

    def test_the_order_chunks_are_found_in_doesnt_matter(self) -> None:
        early, late = World(4), World(4)
        early.chunk((2, 2))
        for key in ((1, 0), (0, 1), (-3, 2), (5, 5)):
            late.chunk(key)
        self.assertEqual(kinds(early.chunk((2, 2))), kinds(late.chunk((2, 2))))

    def test_an_enemy_crossing_into_another_chunk_moves_into_it(self) -> None:
        world = World(1, maps({}))
        bunny = Thing(Kind.BUNNY, (15, 3))
        world.chunk(DEN_KEY).things[bunny.cell] = bunny
        world.move(bunny, (16, 3))
        self.assertIsNone(world.thing_at((15, 3)))
        self.assertIs(world.thing_at((16, 3)), bunny)
        self.assertIn((16, 3), world.chunk((1, 0)).things)

    def test_only_enemies_round_the_head_are_near(self) -> None:
        world = World(1, maps({(2, 1): ("b", *EMPTY[1:]), (3, 0): ("b", *EMPTY[1:])}))
        near = world.enemies_near((8, 8))
        self.assertEqual([thing.cell for thing in near], [(2 * SIZE, SIZE)])

    def test_only_chunks_already_made_are_over_a_box(self) -> None:
        world = World(1, maps({}))
        self.assertEqual(world.made_over((-4, -4), 24, 16), [])
        world.chunk((0, 0))
        world.chunk((1, 0))
        world.chunk((5, 5))
        made = world.made_over((-4, -4), 24, 16)
        self.assertEqual([chunk.key for chunk in made], [(0, 0), (1, 0)])
        self.assertFalse(set(world.chunks) - {(0, 0), (1, 0), (5, 5)}, "none made")

    def test_food_near_is_in_order(self) -> None:
        world = World(1, maps({DEN_KEY: ("  a a", "a", *EMPTY[2:])}))
        self.assertEqual(world.food_near((0, 0)), ((2, 0), (4, 0), (0, 1)))


class ViewTests(unittest.TestCase):
    def test_the_view_starts_round_the_head(self) -> None:
        self.assertEqual(centred((7, 8)), (7 - COLUMNS // 2, 8 - ROWS // 2))
        self.assertTrue(in_view((0, 0), (0, 0)))
        self.assertTrue(in_view((0, 0), (COLUMNS - 1, ROWS - 1)))
        self.assertFalse(in_view((0, 0), (COLUMNS, 0)))
        self.assertFalse(in_view((0, 0), (0, -1)))

    def test_the_view_keeps_still_within_its_margins(self) -> None:
        view = (0, 0)
        for cell in ((MARGIN_ACROSS, MARGIN_DOWN), (COLUMNS - 1 - MARGIN_ACROSS, 8)):
            self.assertEqual(follow(view, cell), view)

    def test_the_view_moves_just_enough_past_them(self) -> None:
        self.assertEqual(follow((0, 0), (COLUMNS - MARGIN_ACROSS, 8)), (1, 0))
        self.assertEqual(follow((0, 0), (MARGIN_ACROSS - 3, 8)), (-3, 0))
        self.assertEqual(follow((0, 0), (8, ROWS - MARGIN_DOWN)), (0, 1))
        self.assertEqual(follow((0, 0), (8, MARGIN_DOWN - 2)), (0, -2))

    def test_the_view_follows_a_run(self) -> None:
        game = play("    S")
        start = game.view
        self.assertTrue(in_view(game.view, game.head))
        moves(game, 30)
        self.assertGreater(game.view[0], start[0], "it moved right with the head")
        self.assertEqual(game.view[1], start[1])
        self.assertEqual(game.head[0] - game.view[0], COLUMNS - 1 - MARGIN_ACROSS)
        made = {chunk.key for chunk in game.world.made_over(game.view, COLUMNS, ROWS)}
        self.assertEqual(made, {chunk_of(game.view), chunk_of((game.view[0] + COLUMNS - 1, 0))})


class RoamTests(unittest.TestCase):
    def test_a_run_waits_in_the_den(self) -> None:
        game = Roam(1)
        self.assertIs(game.phase, Phase.READY)
        self.assertEqual((game.length, game.ring, game.score), (START_LENGTH, 0, 0))
        self.assertEqual(game.head, (7, 8))
        for _ in range(100):
            game.step()
        self.assertEqual(game.head, (7, 8), "nothing moves before the first key")

    def test_there_is_no_edge(self) -> None:
        game = play("    S")
        tap(game, Control.UP)
        moves(game, 1)
        tap(game, Control.LEFT)
        moves(game, 12)
        self.assertEqual(game.head, (-8, 7))
        self.assertFalse(game.stalled)
        self.assertEqual(game.length, START_LENGTH)

    def test_a_new_ring_scores_and_quickens_once(self) -> None:
        game = play("    S")
        self.assertEqual(game.pace, START_PACE)
        moves(game, SIZE - 4)
        self.assertEqual((game.ring, game.score), (1, RING_POINTS))
        self.assertEqual(game.pace, START_PACE - 1)
        tap(game, Control.UP)
        moves(game, 1)
        tap(game, Control.LEFT)
        moves(game, 3)
        self.assertEqual(game.ring, 0)
        tap(game, Control.DOWN)
        moves(game, 1)
        tap(game, Control.RIGHT)
        moves(game, 3)
        self.assertEqual(game.score, RING_POINTS, "a ring scores only the first time")

    def test_the_pace_stops_at_the_fastest(self) -> None:
        game = play("    S")
        game.furthest = 50
        self.assertEqual(game.pace, FASTEST_PACE)

    def test_an_apple_scores_grows_and_is_gone(self) -> None:
        game = play("    Sa")
        moves(game, 1)
        self.assertEqual((game.score, game.length), (1, START_LENGTH + 1))
        self.assertFalse(game.has_food((5, START_ROW)))
        self.assertFalse(game.world.food_near(game.head), "no new apple appears")

    def test_a_stone_stalls_as_in_the_levels(self) -> None:
        game = play("    S#")
        moves(game, 1)
        self.assertTrue(game.stalled)
        self.assertEqual(game.bumped, (5, START_ROW))
        self.assertEqual(game.length, START_LENGTH - 1)

    def test_a_crate_broken_may_leave_food_in_the_world(self) -> None:
        game = play("    ST")  # a treasure crate always leaves an apple
        game.stats = for_level(99)  # a Bite that harms it
        for _ in range(10):
            moves(game, 1)
            if game.thing_at((5, START_ROW)) is None:
                break
        self.assertIsNone(game.thing_at((5, START_ROW)))
        self.assertTrue(game.has_food((5, START_ROW)) or game.length > START_LENGTH)

    def test_only_enemies_near_the_head_move(self) -> None:
        far = ("", "", "", "", "      b", *EMPTY[5:])
        near = ("", "", "", "", "      b", *EMPTY[5:])
        game = play("    S", {(3, 0): far, (1, 1): near})
        far_bunny = game.thing_at((3 * SIZE + 6, 4))
        near_bunny = game.thing_at((SIZE + 6, SIZE + 4))
        assert far_bunny is not None and near_bunny is not None
        moves(game, 3)  # long enough for a bunny's move
        self.assertEqual(far_bunny.cell, (3 * SIZE + 6, 4), "too far off to move")
        self.assertNotEqual(near_bunny.cell, (SIZE + 6, SIZE + 4))

    def test_a_moth_takes_food_near_the_head(self) -> None:
        game = Roam(1, maker=maps({DEN_KEY: ("", "", "", "", "     m a", *EMPTY[5:])}))
        tap(game, Control.RIGHT)
        for _ in range(200):
            game.step()
        self.assertFalse(game.has_food((7, 4)))

    def test_a_run_replays_exactly(self) -> None:
        live = Roam(7, for_level(4))
        for tick in range(4000):
            if tick % 89 == 0:
                tap(live, (Control.RIGHT, Control.DOWN, Control.LEFT, Control.UP)[tick % 4])
            live.step()
        again = replay(lambda seed: Roam(seed, for_level(4)), 7, live.inputs, live.ticks)
        self.assertEqual(list(again.body), list(live.body))
        self.assertEqual(
            (again.score, again.furthest, again.over), (live.score, live.furthest, live.over)
        )


if __name__ == "__main__":
    unittest.main()
