"""Tests for the phone's camera: zoom limits, the tappable size, moving and the part in view."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.ui_mobile.arcade.camera import HIGHEST, MARGIN, TAPPABLE, Camera

AREA = (360.0, 600.0)


def expert() -> Camera:
    camera = Camera(30, 16)
    camera.fit(*AREA)
    return camera


class CameraTests(unittest.TestCase):
    def test_it_opens_just_big_enough_to_tap_in_the_middle(self) -> None:
        camera = expert()
        self.assertEqual(camera.scale, TAPPABLE)
        self.assertTrue(camera.tappable)
        self.assertFalse(camera.whole)
        seen = camera.seen()
        self.assertAlmostEqual(seen.left + seen.width / 2, 15.0)

    def test_a_small_game_fits_whole_and_stays_centred(self) -> None:
        camera = Camera(9, 9)
        fit = camera.fit(*AREA)
        self.assertAlmostEqual(fit.scale, (360 - 2 * MARGIN) / 9)
        self.assertTrue(camera.whole and camera.tappable)
        camera.pan(50, 50)
        self.assertEqual(camera.fit(*AREA), fit, "nothing to move: it all fits")

    def test_zoom_stops_at_the_whole_game_and_at_the_most(self) -> None:
        camera = expert()
        camera.zoom(0.01, 100, 100)
        self.assertAlmostEqual(camera.scale, camera.lowest)
        self.assertAlmostEqual(camera.lowest, (360 - 2 * MARGIN) / 30)
        self.assertTrue(camera.whole)
        self.assertFalse(camera.tappable, "about 11 px a square is too small to tap")
        camera.zoom(100.0, 100, 100)
        self.assertEqual(camera.scale, HIGHEST)

    def test_the_point_pinched_round_stays_put(self) -> None:
        camera = expert()
        before = camera.fit(*AREA).to_game(150, 250)
        camera.zoom(1.5, 150, 250)
        after = camera.fit(*AREA).to_game(150, 250)
        self.assertAlmostEqual(before.x, after.x)
        self.assertAlmostEqual(before.y, after.y)

    def test_moving_stops_at_the_edges(self) -> None:
        camera = expert()
        camera.zoom(2.0, 180, 300)  # 72 px: taller than the screen too
        camera.pan(-100_000, -100_000)
        seen = camera.seen()
        self.assertAlmostEqual(seen.left + seen.width, 30.0)
        self.assertAlmostEqual(seen.top + seen.height, 16.0)
        camera.pan(100_000, 100_000)
        self.assertEqual((camera.left, camera.top), (MARGIN, MARGIN))

    def test_a_new_screen_size_keeps_the_zoom_in_bounds(self) -> None:
        camera = expert()
        camera.zoom(0.01, 0, 0)
        camera.fit(720.0, 600.0)
        self.assertAlmostEqual(camera.scale, camera.lowest, msg="still the whole game")


if __name__ == "__main__":
    unittest.main()
