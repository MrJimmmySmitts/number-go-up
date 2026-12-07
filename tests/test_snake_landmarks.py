"""Tests for the open world's landmarks, and the keys, doors and chests in them."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadekit.core import Control
from snake_worlds import START_ROW, Recorder, den, play, put, steps, tap

from numbergoup.drawing.snake_levels import draw, header_text
from numbergoup.games.snake_levels.chunks import all_reachable, make_chunk, ring_of
from numbergoup.games.snake_levels.landmarks import CHANCE, LANDMARKS, Landmark, landmark_for
from numbergoup.games.snake_levels.maps import SIZE, read_map
from numbergoup.games.snake_levels.modes import boxes_earned
from numbergoup.games.snake_levels.pickups import Food
from numbergoup.games.snake_levels.roam import START_LENGTH
from numbergoup.games.snake_levels.things import Cell, Kind, Thing


def chest_reached(landmark: Landmark) -> bool:
    """Return whether a snake coming in from the edge can open the chest with the keys inside.

    Anything but a stone or a lock can be got past (crates broken, enemies waited
    out). Each round, every key in reach is picked up, then the chest is opened if
    it's in reach and a key is left, or else a door in reach.
    """
    read = read_map(landmark.rows, (0, 0))
    at = {thing.cell: thing.kind for thing in read.things}
    keys = 0
    taken: set[Cell] = set()
    while True:
        reached, locks = _flood(at)
        for cell in reached:
            if at.get(cell) is Kind.KEY and cell not in taken:
                taken.add(cell)
                keys += 1
        if not keys:
            return False
        chests = [cell for cell in locks if at[cell] is Kind.CHEST]
        if chests:
            return True
        if not locks:
            return False
        keys -= 1
        del at[min(locks)]


def _flood(at: dict[Cell, Kind]) -> tuple[set[Cell], set[Cell]]:
    """Return the cells reached from the corner, and the locks next to them."""
    seen, locks, todo = {(0, 0)}, set(), [(0, 0)]
    while todo:
        x, y = todo.pop()
        for step in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if not (0 <= step[0] < SIZE and 0 <= step[1] < SIZE) or step in seen:
                continue
            kind = at.get(step)
            if kind is not None and kind.locked:
                locks.add(step)
            elif kind is not Kind.STONE:
                seen.add(step)
                todo.append(step)
    return seen, locks


class LandmarkTests(unittest.TestCase):
    def test_each_reads_and_joins_its_neighbours(self) -> None:
        for landmark in LANDMARKS:
            read = read_map(landmark.rows, (0, 0))
            edge = [
                thing.cell
                for thing in read.things
                if thing.kind is Kind.STONE and {0, SIZE - 1} & set(thing.cell)
            ]
            self.assertEqual(edge, [], landmark.name)
            self.assertTrue(all_reachable(landmark.rows), landmark.name)
            self.assertIsNone(read.start, landmark.name)

    def test_each_chest_can_be_opened_with_the_keys_inside(self) -> None:
        for landmark in LANDMARKS:
            kinds = [thing.kind for thing in read_map(landmark.rows, (0, 0)).things]
            self.assertEqual(kinds.count(Kind.CHEST), 1, landmark.name)
            self.assertTrue(chest_reached(landmark), landmark.name)

    def test_they_come_in_further_out(self) -> None:
        firsts = [landmark.first for landmark in LANDMARKS]
        self.assertEqual(firsts, sorted(firsts))
        self.assertGreaterEqual(firsts[0], 2, "never in the first ring")

    def test_a_landmark_is_found_now_and_then_and_always_the_same(self) -> None:
        places = [str((x, 5)) for x in range(-300, 300)]
        found = [landmark_for(7, 5, place) for place in places]
        share = sum(landmark is not None for landmark in found) / len(found)
        self.assertAlmostEqual(share, CHANCE, delta=0.04)
        self.assertEqual(found, [landmark_for(7, 5, place) for place in places])
        self.assertIsNone(landmark_for(7, 1, places[0]), "none in the first ring")
        far = {landmark for landmark in found if landmark is not None}
        self.assertEqual(far, set(LANDMARKS), "by ring 5, any of them")

    def test_a_chunk_that_is_a_landmark_is_made_from_its_map(self) -> None:
        key = (1, 3)  # a landmark in a run with seed 1
        landmark = landmark_for(1, ring_of(key), str(key))
        assert landmark is not None
        chunk = make_chunk(1, key)
        origin = (key[0] * SIZE, key[1] * SIZE)
        read = read_map(landmark.rows, origin)
        self.assertEqual(set(chunk.things), {thing.cell for thing in read.things})
        self.assertEqual(chunk.food, read.food)


class LockTests(unittest.TestCase):
    def test_a_key_is_picked_up_in_passing(self) -> None:
        game = play("    Sk")
        steps(game, game.steps_per_move)
        self.assertEqual(game.keys, 1)
        self.assertIsNone(game.thing_at((5, START_ROW)))
        self.assertEqual(game.steps_per_move, game.pace, "a key doesn't slow it")

    def test_a_lock_without_a_key_stalls_but_costs_nothing(self) -> None:
        game = play("    SD")
        steps(game, game.steps_per_move)
        self.assertTrue(game.stalled)
        for _ in range(5):
            tap(game, Control.RIGHT)
            steps(game, 1)
        self.assertEqual(game.length, START_LENGTH)
        self.assertIsNotNone(game.thing_at((5, START_ROW)))

    def test_a_key_opens_a_door_and_the_snake_goes_on(self) -> None:
        game = play("    SkD")
        steps(game, 2 * game.steps_per_move)
        self.assertEqual(game.keys, 0)
        self.assertIsNone(game.thing_at((6, START_ROW)))
        self.assertFalse(game.stalled)
        steps(game, game.steps_per_move)
        self.assertEqual(game.head, (6, START_ROW))

    def test_a_chest_scores_leaves_a_golden_apple_and_earns_a_box(self) -> None:
        game = play("    SkC")
        steps(game, 2 * game.steps_per_move)
        self.assertEqual(game.chests, 1)
        self.assertEqual(game.score, Kind.CHEST.points)
        self.assertIs(game.food_at((6, START_ROW)), Food.GOLDEN)
        self.assertEqual(boxes_earned(game), 1)

    def test_keys_carry_from_chunk_to_chunk(self) -> None:
        game = play("    Sk", more={(2, 0): den("        D")})  # the door at (40, 8)
        steps(game, 37 * game.steps_per_move)
        self.assertEqual(game.keys, 0)
        self.assertIsNone(game.thing_at((40, START_ROW)))

    def test_an_enemy_never_steps_on_a_key_or_a_cobweb(self) -> None:
        game = play("    S", speed=1000)
        beetle = Thing(Kind.BEETLE, (20, 2), way=(1, 0))
        put(game, beetle, Thing(Kind.KEY, (21, 2)))
        steps(game, Kind.BEETLE.steps)
        self.assertEqual(beetle.cell, (19, 2), "it turns back")
        key = game.thing_at((21, 2))
        self.assertIsNotNone(key)
        assert key is not None
        self.assertIs(key.kind, Kind.KEY)


class ShownTests(unittest.TestCase):
    def test_the_keys_held_are_shown_above(self) -> None:
        game = play("    S")
        self.assertEqual(header_text(game)[1], "Furthest ring 0")
        game.keys = 1
        self.assertEqual(header_text(game)[1], "Furthest ring 0 · 1 key")
        game.keys = 2
        self.assertEqual(header_text(game)[1], "Furthest ring 0 · 2 keys")

    def test_keys_doors_and_chests_are_drawn(self) -> None:
        def drawn(kind: Kind) -> int:
            game = play("    S")
            if kind is not Kind.STONE:
                put(game, Thing(kind, (game.view[0] + 2, game.view[1] + 2)))
            sketch = Recorder()
            draw(sketch, game)  # type: ignore[arg-type]
            return len(sketch.marks)

        plain = drawn(Kind.STONE)
        for kind in (Kind.KEY, Kind.DOOR, Kind.CHEST):
            self.assertGreater(drawn(kind), plain, kind)


if __name__ == "__main__":
    unittest.main()
