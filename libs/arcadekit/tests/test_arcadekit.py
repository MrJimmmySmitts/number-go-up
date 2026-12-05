"""Tests for arcadekit: the game core, vectors and collisions."""

from __future__ import annotations

import unittest

from arcadekit import collide
from arcadekit.collide import Ball, Box, Post, Solid, Wall, bounce, move, overlap, pieces
from arcadekit.core import MOST_STEPS, STEP, ArcadeGame, Control, Input, Phase, Stepper, replay
from arcadekit.vector import Vec


class Drift(ArcadeGame):
    """A test game: a dot drifts the way it's steered, picking up random points; Space starts."""

    width = 100.0
    height = 100.0

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.x = 50.0
        self.clicks: list[tuple[float, float, bool]] = []

    def pressed(self, control: Control) -> None:
        if control is Control.ACTION:
            self.start()

    def pointed(self, x: float, y: float, *, alt: bool) -> None:
        self.clicks.append((x, y, alt))

    def update(self) -> None:
        self.x += self.held(Control.RIGHT) - self.held(Control.LEFT)
        self.score += self.random.randint(0, 3)
        if not 0 <= self.x <= self.width:
            self.end()


class CoreTests(unittest.TestCase):
    def test_a_game_waits_for_its_first_move_then_moves_in_steps(self) -> None:
        game = Drift(7)
        self.assertIs(game.phase, Phase.READY)
        game.step()
        self.assertEqual(game.ticks, 0, "time stands still until it starts")
        game.press(Control.ACTION)
        game.press(Control.RIGHT)
        game.press(Control.RIGHT)  # a key repeat is ignored
        for _ in range(10):
            game.step()
        self.assertEqual((game.ticks, game.x), (10, 60.0))
        self.assertAlmostEqual(game.seconds, 10 * STEP)
        game.let_go()
        self.assertFalse(game.held(Control.RIGHT))
        self.assertEqual(
            [(i.kind, i.control) for i in game.inputs],
            [("press", Control.ACTION), ("press", Control.RIGHT),
             ("release", Control.RIGHT), ("release", Control.ACTION)],
        )  # fmt: skip

    def test_a_game_over_takes_no_more_input(self) -> None:
        game = Drift(1)
        game.press(Control.ACTION)
        game.press(Control.LEFT)
        while not game.over:
            game.step()
        ticks = game.ticks
        game.step()
        game.press(Control.RIGHT)
        game.point(5, 5)
        self.assertEqual((game.ticks, game.clicks), (ticks, []))
        self.assertFalse(game.held(Control.LEFT), "nothing is held once it's over")

    def test_a_replay_plays_out_exactly_the_same(self) -> None:
        live = Drift(42)
        live.press(Control.ACTION)
        for tick in range(300):
            if tick == 20:
                live.press(Control.LEFT)
            if tick == 60:
                live.release(Control.LEFT)
                live.point(3.0, 4.0, alt=True)
            live.step()
        again = replay(Drift, 42, live.inputs, live.ticks)
        self.assertEqual((again.x, again.score, again.ticks), (live.x, live.score, live.ticks))
        self.assertEqual(again.clicks, [(3.0, 4.0, True)])
        other = replay(Drift, 43, live.inputs, live.ticks)
        self.assertNotEqual(other.score, live.score, "another seed, other luck")
        self.assertEqual(Input(3, "press", Control.UP).tick, 3)

    def test_the_stepper_turns_real_time_into_whole_steps(self) -> None:
        stepper = Stepper()
        self.assertEqual(stepper.advance(STEP * 2.5), 2)
        self.assertEqual(stepper.advance(STEP * 0.6), 1, "the leftover counts")
        self.assertEqual(stepper.advance(-1), 0, "the clock going back makes no steps")
        self.assertEqual(stepper.advance(10.0), MOST_STEPS, "after a stall it skips ahead")
        self.assertEqual(stepper.advance(STEP * 0.9), 0, "and drops what was left over")
        stepper.advance(STEP / 2)
        stepper.reset()
        self.assertEqual(stepper.advance(STEP / 2), 0)


class VectorTests(unittest.TestCase):
    def test_vector_sums(self) -> None:
        a, b = Vec(3, 4), Vec(1, -2)
        self.assertEqual((a + b, a - b, a * 2, 2 * a, -a), (Vec(4, 2), Vec(2, 6), Vec(6, 8),
                                                              Vec(6, 8), Vec(-3, -4)))  # fmt: skip
        self.assertEqual((a.dot(b), a.cross(b), a.length), (-5, -10, 5.0))
        self.assertEqual(a.normalised(), Vec(0.6, 0.8))
        self.assertEqual(Vec().normalised(), Vec())
        self.assertEqual(a.perpendicular(), Vec(-4, 3))
        self.assertEqual(a.clamped(2.5), Vec(1.5, 2.0))
        self.assertEqual(a.clamped(10), a)


class CollideTests(unittest.TestCase):
    def test_overlaps_with_each_kind_of_solid(self) -> None:
        floor = Wall(Vec(0, 10), Vec(100, 10))
        hit = overlap(Vec(50, 9), 2, floor)
        assert hit is not None
        self.assertEqual((hit.normal, hit.depth), (Vec(0, -1), 1))
        self.assertIsNone(overlap(Vec(50, 7), 2, floor))
        end = overlap(Vec(101, 10.5), 2, floor)  # past the end: off the end point
        assert end is not None
        self.assertAlmostEqual(end.normal.length, 1)

        brick = Box(10, 10, 30, 20)
        side = overlap(Vec(9, 15), 2, brick)
        assert side is not None
        self.assertEqual((side.normal, side.depth), (Vec(-1, 0), 1))
        inside = overlap(Vec(12, 19), 2, brick)  # deep inside: out of the nearest side
        assert inside is not None
        self.assertEqual((inside.normal, inside.depth), (Vec(0, 1), 3))

        bumper = Post(Vec(0, 0), 5)
        knock = overlap(Vec(0, -6), 2, bumper)
        assert knock is not None
        self.assertEqual((knock.normal, knock.depth), (Vec(0, -1), 1))
        self.assertIsNone(overlap(Vec(0, -8), 2, bumper))

    def test_bouncing(self) -> None:
        up = Vec(0, -1)
        self.assertEqual(bounce(Vec(3, 4), up), Vec(3, -4))
        self.assertEqual(bounce(Vec(3, 4), up, restitution=0.5), Vec(3, -2))
        self.assertEqual(bounce(Vec(4, 4), up, friction=0.25), Vec(3, -4))
        self.assertEqual(bounce(Vec(3, -4), up), Vec(3, -4), "already leaving")

    def test_a_ball_bounces_off_a_wall(self) -> None:
        ball = Ball(Vec(50, 5), Vec(1, 4), 2)
        floor = Wall(Vec(0, 10), Vec(100, 10), tag="floor")
        hits = move(ball, [floor])
        self.assertEqual([h.solid.tag for h in hits], ["floor"])
        self.assertLess(ball.velocity.y, 0, "on its way back up")
        self.assertLessEqual(ball.position.y, 8)

    def test_a_fast_ball_never_passes_through_a_thin_wall(self) -> None:
        self.assertEqual(pieces(Vec(0, 100), 2), 100)
        self.assertEqual(pieces(Vec(), 2), 1)
        for speed in (5, 37, 400):
            ball = Ball(Vec(50, 0), Vec(0.3, speed), 1)
            move(ball, [Wall(Vec(0, 3), Vec(100, 3))])
            self.assertLess(ball.position.y, 3, f"tunnelled at speed {speed}")

    def test_a_ball_in_a_box_of_walls_stays_inside(self) -> None:
        walls: list[Solid] = [
            Wall(Vec(0, 0), Vec(100, 0)),
            Wall(Vec(100, 0), Vec(100, 100)),
            Wall(Vec(100, 100), Vec(0, 100)),
            Wall(Vec(0, 100), Vec(0, 0)),
            Post(Vec(50, 50), 8),
            Box(20, 20, 30, 30),
        ]
        ball = Ball(Vec(10, 80), Vec(7.3, -11.9), 2)
        for _ in range(2000):
            move(ball, walls)
            self.assertTrue(0 < ball.position.x < 100 and 0 < ball.position.y < 100)
        self.assertAlmostEqual(ball.velocity.length, Vec(7.3, -11.9).length, places=6,
                               msg="full bounces keep the speed")  # fmt: skip
        self.assertEqual(collide.MOST_PUSHES, 4)


if __name__ == "__main__":
    unittest.main()
