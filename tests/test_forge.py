"""Tests for Brick Breaker's forge: the stats, the cast, the blade, the walls and the rules."""

from __future__ import annotations

import os
import random
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arcadekit.core import Control, replay
from arcadekit.vector import Vec

from numbergoup.games.arcade.growth import raise_in_turn
from numbergoup.games.brick_court import BALLS, COLUMNS, HEIGHT, PADDLE_WIDTH
from numbergoup.games.forge.blade import START, Grade, grade_of, tempered
from numbergoup.games.forge.blocks import Block, Kind
from numbergoup.games.forge.commissions import HANDMADE, MOST_ROWS, Commission, read
from numbergoup.games.forge.game import QUENCHES, RUST_STEPS, Forge
from numbergoup.games.forge.generate import LONGEST_ANVIL, generate
from numbergoup.games.forge.stats import MOST, ORDER, SmithStats, for_level


def forge(*wall: str, stats: SmithStats | None = None) -> Forge:
    """Return a run of a one-commission forge with ``wall``, the ball still waiting."""
    return Forge(1, stats, commissions=[Commission("Test", wall)])


def warm(game: Forge, heat: int) -> None:
    """Put the ball in play at ``heat``."""
    game.serve()
    game.away = heat * game.stats.heat_steps


def tap(game: Forge, control: Control) -> None:
    game.press(control)
    game.release(control)


class StatsTests(unittest.TestCase):
    def test_stats_rise_in_turn_up_to_their_most(self) -> None:
        self.assertEqual(raise_in_turn(1, ("a", "b"), {"a": 1, "b": 2}), {"a": 0, "b": 0})
        self.assertEqual(raise_in_turn(3, ("a", "b"), {"a": 1, "b": 2}), {"a": 1, "b": 1})
        self.assertEqual(raise_in_turn(9, ("a", "b"), {"a": 1, "b": 2}), {"a": 1, "b": 2})

    def test_might_level_one_is_the_plain_smith(self) -> None:
        plain = for_level(1)
        self.assertEqual(plain, SmithStats())
        self.assertEqual(for_level(0), plain)
        self.assertEqual((plain.damage, plain.paddle_width, plain.balls), (1, PADDLE_WIDTH, BALLS))
        self.assertFalse(plain.sees_rust or plain.sees_cracks)
        self.assertIn("the plain smith", plain.summary)

    def test_each_level_raises_the_next_stat(self) -> None:
        self.assertEqual(for_level(3), SmithStats(arm=1, grip=1, might=3))
        self.assertEqual(for_level(3).summary, "Might 3: Arm +1 · Grip +1")
        top = for_level(99)
        self.assertEqual({name: getattr(top, name) for name in ORDER}, MOST)
        self.assertEqual(top.damage, 3)
        self.assertGreater(top.paddle_width, PADDLE_WIDTH)
        self.assertGreater(top.heat_steps, SmithStats().heat_steps)
        self.assertEqual(top.balls, BALLS + 2)
        self.assertTrue(top.sees_rust and top.sees_cracks)


class CastTests(unittest.TestCase):
    def test_every_map_character_stands_for_one_kind(self) -> None:
        chars = [kind.char for kind in Kind]
        self.assertEqual(len(chars), len(set(chars)))
        self.assertIs(Kind.from_char("C"), Kind.CARBON)
        self.assertIsNone(Kind.from_char("?"))

    def test_good_bad_and_unbreakable(self) -> None:
        self.assertGreater(Kind.ORE.quality, 0)
        self.assertGreater(Kind.CARBON.quality, Kind.ORE.quality)
        self.assertTrue(all(kind.quality < 0 and kind.bad for kind in (Kind.SLAG, Kind.CRACK)))
        needed = [kind for kind in Kind if kind.needed]
        self.assertEqual(needed, [Kind.IRON, Kind.ORE, Kind.CARBON])
        anvil = Block(Kind.ANVIL)
        self.assertFalse(any(anvil.harm(99) for _ in range(5)))

    def test_every_hit_does_at_least_one_damage(self) -> None:
        carbon = Block(Kind.CARBON)
        self.assertFalse(carbon.harm(0))
        self.assertFalse(carbon.harm(1))
        self.assertTrue(carbon.harm(1))


class BladeTests(unittest.TestCase):
    def test_grades_by_quality(self) -> None:
        self.assertIs(grade_of(0), Grade.SCRAP)
        self.assertIs(grade_of(19.9), Grade.SCRAP)
        self.assertIs(grade_of(START), Grade.FINE)
        self.assertIs(grade_of(20), Grade.PLAIN)
        self.assertIs(grade_of(79), Grade.SUPERIOR)
        self.assertIs(grade_of(80), Grade.MASTERWORK)
        bonuses = [grade.bonus for grade in Grade]
        self.assertEqual(bonuses, sorted(bonuses))

    def test_heat_multiplies_good_and_bad_and_quality_stays_in_bounds(self) -> None:
        self.assertEqual(tempered(50, 4, 0), 54)
        self.assertEqual(tempered(50, 4, 3), 62)
        self.assertEqual(tempered(50, -4, 3), 38)
        self.assertEqual(tempered(98, 8, 3), 100)
        self.assertEqual(tempered(2, -5, 2), 0)


class CommissionTests(unittest.TestCase):
    def test_the_handmade_walls_bring_in_the_cast_one_kind_at_a_time(self) -> None:
        seen: set[Kind] = set()
        brought = []
        for commission in HANDMADE:
            kinds = {block.kind for block in read(commission).values()}
            brought.append(kinds - seen - {Kind.IRON})
            seen |= kinds
        self.assertEqual(
            brought,
            [{Kind.ORE}, {Kind.SLAG}, {Kind.CARBON, Kind.ANVIL}, {Kind.CRACK}, {Kind.RUST}],
        )

    def test_a_bad_map_is_refused(self) -> None:
        for wall in (
            ("i",) * (MOST_ROWS + 1),
            ("i" * (COLUMNS + 1),),
            ("i?",),
            ("ss##",),
        ):
            with self.subTest(wall), self.assertRaises(ValueError):
                read(Commission("Bad", wall))

    def test_generated_walls_grow_harder_and_never_shut_a_block_in(self) -> None:
        first = generate(0, random.Random(1))
        self.assertEqual(first, generate(0, random.Random(1)), "seeded")
        for depth in range(12):
            for seed in range(20):
                commission = generate(depth, random.Random(seed))
                kinds = {block.kind for block in read(commission).values()}
                if depth < 1:
                    self.assertNotIn(Kind.CRACK, kinds)
                if depth < 2:
                    self.assertNotIn(Kind.RUST, kinds)
                for line in commission.wall:
                    anvil = "".join(ch if ch == "#" else " " for ch in line).split()
                    self.assertLessEqual(len(anvil), 1, line)
                    self.assertTrue(all(len(run) <= LONGEST_ANVIL for run in anvil), line)
        self.assertLess(len(first.wall), len(generate(9, random.Random(1)).wall))
        self.assertEqual(len(generate(99, random.Random(1)).wall), MOST_ROWS)


class ForgeTests(unittest.TestCase):
    def test_a_run_starts_at_the_first_commission(self) -> None:
        game = Forge(1)
        self.assertEqual(game.commission, HANDMADE[0])
        self.assertEqual((game.quality, game.grade, game.heat), (START, Grade.FINE, 0))
        self.assertEqual(game.quenches, QUENCHES)
        self.assertTrue(game.serving)

    def test_might_gives_the_paddle_and_the_balls(self) -> None:
        game = Forge(1, for_level(99))
        self.assertEqual(game.paddle.width, for_level(99).paddle_width)
        self.assertEqual(game.balls, BALLS + 2)

    def test_breaking_moves_the_quality_by_the_heat(self) -> None:
        game = forge("oos", "i")
        warm(game, 0)
        self.assertTrue(game.strike((0, 0)))
        self.assertEqual(game.quality, START + 3)
        self.assertEqual(game.broken, [(0, 0)])
        warm(game, 3)
        self.assertEqual(game.heat, 3)
        game.strike((1, 0))
        self.assertEqual(game.quality, START + 3 + 9)
        game.strike((2, 0))
        self.assertEqual(game.quality, START + 3 + 9 - 15)
        self.assertEqual(game.score, 2 + 2 + 1)

    def test_carbon_takes_hits_and_arm_takes_fewer(self) -> None:
        plain = forge("C", "i")
        plain.serve()
        self.assertTrue(plain.strike((0, 0)))
        self.assertTrue(plain.strike((0, 0)))
        self.assertIn((0, 0), plain.blocks, "two hits leave carbon standing")
        plain.strike((0, 0))
        self.assertNotIn((0, 0), plain.blocks)
        strong = forge("C", "i", stats=for_level(99))
        strong.serve()
        strong.strike((0, 0))
        self.assertNotIn((0, 0), strong.blocks)

    def test_anvil_stone_never_breaks_and_doesnt_count(self) -> None:
        game = forge("#i")
        game.serve()
        self.assertFalse(game.strike((0, 0)))
        self.assertIn((0, 0), game.blocks)

    def test_heat_builds_off_the_paddle_and_cools_on_it(self) -> None:
        game = forge("i")
        self.assertEqual(game.heat, 0, "a waiting ball is cold")
        game.serve()
        for _ in range(game.stats.heat_steps):
            game.in_play()
        self.assertEqual(game.heat, 1)
        for _ in range(game.stats.heat_steps * 10):
            game.in_play()
        self.assertEqual(game.heat, 3, "white hot at most")
        game.on_paddle()
        self.assertEqual(game.heat, 0)

    def test_quench_cools_a_warm_ball_three_times_a_wall(self) -> None:
        game = forge("i")
        game.start()
        self.assertFalse(game.quench(), "nothing to cool while it waits")
        for _ in range(QUENCHES):
            warm(game, 2)
            tap(game, Control.DOWN)
            self.assertEqual(game.heat, 0)
        warm(game, 2)
        self.assertFalse(game.quench(), "none left")
        self.assertEqual(game.heat, 2)
        game.away = 0
        self.assertFalse(game.quench(), "a cold ball isn't quenched")

    def test_a_wall_is_cleared_with_the_bad_blocks_standing(self) -> None:
        game = Forge(1, commissions=[Commission("One", ("ois#",)), Commission("Two", ("i",))])
        game.serve()
        game.strike((0, 0))
        self.assertFalse(game.wall_done())
        game.strike((1, 0))
        self.assertTrue(game.wall_done())
        game.finish_wall()
        self.assertEqual(game.blades, [Grade.FINE])
        self.assertEqual(game.score, 1 + 2 + Grade.FINE.bonus)
        self.assertEqual((game.wall, game.commission.name), (2, "Two"))
        self.assertEqual((game.quality, game.quenches), (START, QUENCHES))

    def test_after_the_handmade_walls_come_generated_ones(self) -> None:
        game = Forge(3)
        after = game.commission_for(len(HANDMADE) + 1)
        self.assertNotIn(after, HANDMADE)
        self.assertTrue(read(after))

    def test_a_crack_runs_into_the_block_chosen_for_it(self) -> None:
        game = forge("ixo", "iii")
        target = game.spread[1, 0]
        self.assertIn(target, {(0, 0), (2, 0), (1, 1)})
        game.serve()
        game.strike((1, 0))
        self.assertIs(game.blocks[target].kind, Kind.CRACK)
        self.assertIn(target, game.spread, "the new crack has its own way to go")

    def test_rust_spreads_while_the_ball_is_in_play(self) -> None:
        game = forge("ri", "#")
        self.assertEqual(game.spread, {(0, 0): (1, 0)})
        game.serve()
        for _ in range(RUST_STEPS - 1):
            game.in_play()
        self.assertIs(game.blocks[1, 0].kind, Kind.IRON)
        game.in_play()
        self.assertIs(game.blocks[1, 0].kind, Kind.RUST)
        self.assertTrue(game.wall_done(), "nothing good left to break")

    def test_spreading_needs_a_good_block_beside_it(self) -> None:
        game = forge("rs#", "i")
        self.assertEqual(game.spread, {(0, 0): (0, 1)})
        game.serve()
        game.strike((0, 1))
        self.assertEqual(game.spread, {}, "slag and anvil stone don't rust")

    def test_eye_shows_where_rust_and_cracks_go(self) -> None:
        wall = ("ri", "ii", "xi")
        self.assertEqual(forge(*wall).warnings(), [])
        rust_only = forge(*wall, stats=SmithStats(eye=1))
        self.assertEqual(rust_only.warnings(), [rust_only.spread[0, 0]])
        both = forge(*wall, stats=SmithStats(eye=2))
        self.assertEqual(both.warnings(), sorted(both.spread.values()))

    def test_the_run_ends_with_the_last_ball(self) -> None:
        game = forge("i")
        game.balls = 1
        game.start()
        game.serve()
        game.ball.position = Vec(1, HEIGHT + 5)
        game.ball.velocity = Vec(0, 1)
        game.step()
        self.assertTrue(game.over)
        self.assertFalse(game.won)

    def test_the_ball_breaks_blocks_in_play(self) -> None:
        game = Forge(1)
        tap(game, Control.UP)
        for _ in range(4000):
            game.step()
            if game.score:
                break
        self.assertGreater(game.score, 0)
        self.assertLess(len(game.blocks), len(read(HANDMADE[0])))

    def test_a_run_replays_exactly(self) -> None:
        live = Forge(5, for_level(4))
        for tick in range(6000):
            if tick % 173 == 0:
                tap(live, (Control.UP, Control.LEFT, Control.DOWN, Control.RIGHT)[tick // 173 % 4])
            live.step()
        again = replay(lambda seed: Forge(seed, for_level(4)), 5, live.inputs, live.ticks)
        self.assertEqual(again.blocks, live.blocks)
        self.assertEqual(
            (again.score, again.quality, again.wall, again.balls),
            (live.score, live.quality, live.wall, live.balls),
        )


if __name__ == "__main__":
    unittest.main()
