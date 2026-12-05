"""Tests for the Flet back end: the canvas sketch's marks, leaving out what's unseen, and reuse."""

from __future__ import annotations

import unittest

try:
    import flet
except ImportError:  # the Flet back end is optional
    flet = None  # type: ignore[assignment]

from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.sketch import XY

THEME = Palette("test", *(f"#{n:02X}{n:02X}{n:02X}" for n in range(19)))


@unittest.skipIf(flet is None, "Flet isn't installed")
class CanvasSketchTests(unittest.TestCase):
    def test_it_draws_every_kind_of_mark_and_each_makes_a_shape(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch
        from sketchkit.flet.shapes import make_all

        sketch = CanvasSketch(Fit(10.0, 0.0, 0.0), THEME)
        sketch.frame(0, 0, 10, 10)
        sketch.placeholder(1, 1, 2, 2, "stand-in")
        sketch.circle(XY(5, 5), 1, line=THEME.red, fill=THEME.green)
        sketch.banner("Tap to start", 10, None)
        self.assertEqual(len(make_all(sketch.marks)), len(sketch.marks))
        self.assertEqual(sketch.pixels(2), 20.0)
        self.assertGreaterEqual(sketch.points(0.01), 1.0, "never smaller than a point")

    def test_what_is_out_of_sight_is_left_out(self) -> None:
        from sketchkit.flet.canvas import CanvasSketch

        sketch = CanvasSketch(Fit(10.0, 0.0, 0.0), THEME, (0.0, 0.0, 100.0, 100.0))
        for x in range(30):
            sketch.box(x, 0, 1, 1, fill=THEME.text)
        self.assertEqual(len(sketch.marks), 11, "the squares from 0 to 100 pixels across")
        sketch.line(XY(50, 50), XY(60, 60))
        sketch.text(50, 50, "far off")
        sketch.circle(XY(50, 50), 1, fill=THEME.red)
        self.assertEqual(len(sketch.marks), 11, "none of them in sight")


@unittest.skipIf(flet is None, "Flet isn't installed")
class ShapeCacheTests(unittest.TestCase):
    def test_unchanged_marks_keep_their_shapes_and_a_still_frame_sends_nothing(self) -> None:
        from sketchkit.flet.marks import CIRCLE, RECT
        from sketchkit.flet.shapes import ShapeCache

        square = (RECT, 0.0, 0.0, 10.0, 10.0, 2.0, "#ff0000", None)
        ball = (CIRCLE, 5.0, 5.0, 3.0, "#00ff00", 1.5)
        cache = ShapeCache()
        first = cache.shapes([square, ball])
        assert first is not None
        self.assertIsNone(cache.shapes([square, ball]), "nothing changed")
        moved = (CIRCLE, 6.0, 5.0, 3.0, "#00ff00", 1.5)
        second = cache.shapes([moved, square])
        assert second is not None
        self.assertIs(second[1], first[0], "the same square, wherever it is in the list")
        self.assertIsNot(second[0], first[1], "the ball moved: a new shape")

    def test_an_unknown_mark_is_refused(self) -> None:
        from sketchkit.flet.shapes import make

        with self.assertRaises(ValueError):
            make(("blob", 1.0))


if __name__ == "__main__":
    unittest.main()
