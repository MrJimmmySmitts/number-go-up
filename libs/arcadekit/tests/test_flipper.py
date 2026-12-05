"""Tests for arcadekit's flipper: swinging, falling back, and striking the ball."""

from __future__ import annotations

import math
import unittest

from arcadekit.collide import Ball
from arcadekit.flipper import Flipper
from arcadekit.vector import Vec

STEP = 1 / 120


def flipper(side: int = 1) -> Flipper:
    """Return a flipper reaching ``side`` from (0, 0): resting 30 degrees down, up to 30 up."""
    return Flipper(
        Vec(0, 0),
        length=10,
        radius=1,
        side=side,
        rest=math.radians(30),
        up=math.radians(-30),
        swing=math.radians(1800),
        fall=math.radians(900),
    )


class FlipperTests(unittest.TestCase):
    def test_it_swings_up_while_held_and_falls_back_when_let_go(self) -> None:
        bar = flipper()
        self.assertGreater(bar.tip.y, 0, "at rest it points down")
        bar.held = True
        bar.turn(STEP)
        self.assertLess(bar.turning, 0, "swinging up")
        for _ in range(20):
            bar.turn(STEP)
        self.assertTrue(bar.raised)
        self.assertEqual(bar.turning, 0.0, "stopped at the top")
        self.assertLess(bar.tip.y, 0)
        bar.held = False
        bar.turn(STEP)
        self.assertGreater(bar.turning, 0, "falling back")
        for _ in range(40):
            bar.turn(STEP)
        self.assertAlmostEqual(bar.angle, bar.rest)
        self.assertFalse(bar.raised)

    def test_a_left_flipper_reaches_the_other_way(self) -> None:
        self.assertGreater(flipper(1).tip.x, 0)
        self.assertLess(flipper(-1).tip.x, 0)

    def test_a_fast_swing_is_cut_into_pieces_and_a_still_one_isnt(self) -> None:
        bar = flipper()
        self.assertEqual(bar.pieces(STEP), 1, "at rest, not moving")
        bar.held = True
        self.assertGreater(bar.pieces(STEP), 1, "the tip would move more than half its radius")

    def test_the_tip_hits_harder_than_near_the_pivot(self) -> None:
        bar = flipper()
        bar.held = True
        bar.turn(STEP)
        near, far = bar.surface(Vec(2, 0)), bar.surface(bar.tip)
        self.assertGreater(far.length, near.length)

    def test_a_rising_flipper_knocks_a_resting_ball_upwards(self) -> None:
        bar = flipper()
        bar.held = True
        bar.turn(STEP)
        on_top = bar.pivot + bar.direction() * 8 + Vec(0, -1.5)
        ball = Ball(on_top, Vec(0, 0), radius=1)
        self.assertTrue(bar.strike(ball, STEP))
        self.assertLess(ball.velocity.y, 0, "sent up")
        far = Ball(Vec(0, -50), Vec(0, 0), radius=1)
        self.assertFalse(bar.strike(far, STEP), "out of reach")


if __name__ == "__main__":
    unittest.main()
