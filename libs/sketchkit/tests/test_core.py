"""Tests for sketchkit's core: fitting a game on an area, points and blending colours."""

from __future__ import annotations

import unittest

from sketchkit.fit import Fit
from sketchkit.palette import mix
from sketchkit.sketch import XY

MARGIN = 12


class FitTests(unittest.TestCase):
    def test_the_fit_keeps_the_shape_and_centres(self) -> None:
        fit = Fit.of(160, 100, 1000 + 2 * MARGIN, 300 + 2 * MARGIN, MARGIN)
        self.assertEqual(fit.scale, 3.0)
        self.assertEqual((fit.left, fit.top), ((1024 - 480) / 2, MARGIN))
        back = fit.to_game(*fit.to_screen(12, 34))
        self.assertAlmostEqual(back.x, 12)
        self.assertAlmostEqual(back.y, 34)

    def test_a_tiny_area_never_divides_by_nothing(self) -> None:
        self.assertGreater(Fit.of(10, 10, 0, 0, MARGIN).scale, 0)


class PaletteTests(unittest.TestCase):
    def test_mix_blends_between_two_colours(self) -> None:
        self.assertEqual(mix("#000000", "#FFFFFF", 0.0), "#000000")
        self.assertEqual(mix("#000000", "#FFFFFF", 1.0), "#FFFFFF")
        self.assertEqual(mix("#000000", "#FF8000", 0.5), "#804000")

    def test_a_point_is_anything_with_x_and_y(self) -> None:
        self.assertEqual(XY(1.0, 2.0).x, 1.0)


if __name__ == "__main__":
    unittest.main()
