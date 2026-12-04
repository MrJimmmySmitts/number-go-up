"""Tests for Brick Breaker's rules."""

from __future__ import annotations

import math
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.games.arcade.core import STEP, STEPS_A_SECOND, Control, Phase, replay
from numbergoup.games.arcade.vector import Vec
from numbergoup.games.bricks import (
    BALL_RADIUS,
    BALLS,
    COLUMNS,
    FLATTEST,
    HEIGHT,
    KEY_SPEED,
    PADDLE_TOP,
    PADDLE_WIDTH,
    ROWS,
    SHRUNK_WIDTH,
    SPEEDS,
    STEEPEST,
    WALL_TOP,
    WIDTH,
    Bricks,
    Colour,
    row_colour,
)


def served(seed: int = 1) -> Bricks:
    game = Bricks(seed)
    game.press(Control.ACTION)
    game.release(Control.ACTION)
    return game


def fling(game: Bricks, at: Vec, heading: Vec) -> None:
    """Put the ball at ``at`` moving along ``heading`` at its speed."""
    game.serving = False
    game.ball.position = at
    game.ball.velocity = heading.normalised() * (game.speed * STEP)


def run(game: Bricks, seconds: float) -> None:
    for _ in range(round(seconds * STEPS_A_SECOND)):
        game.step()


def angle_from_up(velocity: Vec) -> float:
    return math.atan2(velocity.x, -velocity.y)


class LayoutTests(unittest.TestCase):
    def test_a_full_wall_of_four_colours(self) -> None:
        game = Bricks(1)
        self.assertEqual(len(game.bricks), COLUMNS * ROWS)
        self.assertEqual(
            [row_colour(r) for r in range(ROWS)],
            [Colour.RED] * 2 + [Colour.ORANGE] * 2 + [Colour.GREEN] * 2 + [Colour.YELLOW] * 2,
        )
        self.assertEqual(sum(c.points for c in game.bricks.values()) * 2, 896)
        self.assertEqual((game.balls, game.wall, game.score), (BALLS, 1, 0))

    def test_it_waits_with_the_ball_on_the_paddle(self) -> None:
        game = Bricks(1)
        game.step()
        self.assertIs(game.phase, Phase.READY)
        self.assertTrue(game.serving)
        self.assertEqual(game.ball.position, Vec(WIDTH / 2, PADDLE_TOP - BALL_RADIUS))


class PaddleTests(unittest.TestCase):
    def test_keys_move_the_paddle_and_carry_the_waiting_ball(self) -> None:
        game = Bricks(1)
        game.press(Control.LEFT)
        self.assertIs(game.phase, Phase.PLAYING, "a move starts it")
        run(game, 0.25)
        self.assertAlmostEqual(game.paddle.x, WIDTH / 2 - KEY_SPEED * 0.25)
        self.assertTrue(game.serving, "moving doesn't serve")
        self.assertAlmostEqual(game.ball.position.x, game.paddle.x)
        run(game, 2)
        self.assertAlmostEqual(game.paddle.x, PADDLE_WIDTH / 2, msg="it stops at the wall")

    def test_the_paddle_follows_the_mouse(self) -> None:
        game = Bricks(1)
        game.aim(3.0, 20.0)
        self.assertAlmostEqual(game.paddle.x, 3.0, msg="before the start, at once")
        game.press(Control.RIGHT)
        game.release(Control.RIGHT)
        game.aim(20.0, 20.0)
        game.step()
        self.assertLess(game.paddle.x, 20.0, "then at a quick but limited speed")
        run(game, 0.5)
        self.assertAlmostEqual(game.paddle.x, 20.0)
        game.press(Control.LEFT)
        game.step()
        self.assertLess(game.paddle.x, 20.0, "the keys take over")

    def test_a_click_serves(self) -> None:
        game = Bricks(1)
        game.point(10.0, 30.0)
        self.assertFalse(game.serving)
        self.assertIs(game.phase, Phase.PLAYING)
        self.assertLess(game.ball.velocity.y, 0, "up")
        self.assertAlmostEqual(game.ball.velocity.length, SPEEDS[0] * STEP)

    def test_where_the_ball_lands_sets_its_angle(self) -> None:
        for offset, expected in ((0.0, 0.0), (0.9, 0.9 * STEEPEST), (-0.5, None)):
            game = served()
            reach = PADDLE_WIDTH / 2 + BALL_RADIUS
            fling(game, Vec(WIDTH / 2 + offset * reach, PADDLE_TOP - 3), Vec(0, 1))
            run(game, 0.5)
            self.assertLess(game.ball.velocity.y, 0, f"bounced up at {offset}")
            angle = angle_from_up(game.ball.velocity)
            if expected is None:
                self.assertLess(angle, 0, "left of the middle goes left")
            else:
                self.assertAlmostEqual(angle, expected, places=2)
            self.assertAlmostEqual(game.ball.velocity.length, game.speed * STEP)


class BallTests(unittest.TestCase):
    def test_a_ball_breaks_a_brick_scores_and_bounces(self) -> None:
        game = served()
        game.bricks.pop((7, 7))  # a gap, so it meets row 6 from below
        fling(game, Vec(15.0, 20.0), Vec(0, -1))
        run(game, 1)
        self.assertNotIn((7, 6), game.bricks)
        self.assertEqual((game.score, game.hits), (Colour.YELLOW.points, 1))
        self.assertGreater(game.ball.velocity.y, 0, "back down")

    def test_it_speeds_up_after_4_and_12_hits_and_on_orange_and_red(self) -> None:
        game = served()
        self.assertEqual(game.speed, SPEEDS[0])
        for count, expected in ((4, SPEEDS[1]), (12, SPEEDS[2])):
            game.hits = count - 1
            fling(game, Vec(1.0 + count, WALL_TOP + ROWS + 2), Vec(0, -1))
            run(game, 0.3)
            self.assertEqual(game.speed, expected, f"after {count} hits")
        game.speed_ups.add("orange")
        game.speed_ups.add("red")
        self.assertEqual(game.speed, SPEEDS[4])

    def test_reaching_the_back_wall_shrinks_the_paddle(self) -> None:
        game = served()
        fling(game, Vec(10.0, 2.0), Vec(0, -1))
        run(game, 0.2)
        self.assertTrue(game.shrunk)
        self.assertEqual(game.paddle.width, SHRUNK_WIDTH)

    def test_the_ball_never_runs_flat(self) -> None:
        game = served()
        fling(game, Vec(10.0, 20.0), Vec(1, -0.01))
        game.step()
        slope = abs(game.ball.velocity.y) / game.ball.velocity.length
        self.assertAlmostEqual(slope, math.sin(FLATTEST))

    def test_a_missed_ball_is_lost_and_the_last_ends_it(self) -> None:
        game = served()
        for left in range(BALLS - 1, -1, -1):
            fling(game, Vec(1.0, HEIGHT - 1), Vec(0, 1))
            game.paddle = game.paddle.__class__(WIDTH - 3, game.paddle.width)
            run(game, 0.5)
            self.assertEqual(game.balls, left)
            if left:
                self.assertTrue(game.serving, "the next waits on the paddle")
        self.assertTrue(game.over)
        self.assertFalse(game.won)

    def test_clearing_two_walls_wins(self) -> None:
        game = served()
        game.bricks = {(0, 7): Colour.YELLOW}
        fling(game, Vec(1.0, 20.0), Vec(0, -1))
        run(game, 1)
        self.assertEqual(game.wall, 2)
        self.assertEqual(len(game.bricks), COLUMNS * ROWS, "a new wall")
        self.assertTrue(game.serving)
        self.assertFalse(game.over)
        game.serve()
        game.bricks = {(0, 7): Colour.YELLOW}
        fling(game, Vec(1.0, 20.0), Vec(0, -1))
        run(game, 1)
        self.assertTrue(game.won)
        self.assertTrue(game.over)

    def test_it_stays_in_the_field_through_a_long_rally(self) -> None:
        game = served(5)
        for _ in range(60 * STEPS_A_SECOND):
            game.target = game.ball.position.x - 0.8  # a perfect player, aiming to angle it
            game.step()
            ball = game.ball.position
            self.assertTrue(-0.01 < ball.x < WIDTH + 0.01 and ball.y > -0.01, ball)
            if game.over:
                break
        self.assertEqual(game.balls, BALLS, "a perfect player loses none")
        self.assertGreater(game.score, 100)

    def test_a_game_replays_exactly(self) -> None:
        live = Bricks(42)
        live.aim(9.0, 30.0)
        live.point(9.0, 30.0)
        for tick in range(5 * STEPS_A_SECOND):
            if tick % 30 == 0:
                live.aim(live.ball.position.x, 30.0)
            live.step()
        again = replay(Bricks, 42, live.inputs, live.ticks)
        self.assertEqual((again.score, again.bricks), (live.score, live.bricks))
        self.assertEqual(again.ball.position, live.ball.position)


if __name__ == "__main__":
    unittest.main()
