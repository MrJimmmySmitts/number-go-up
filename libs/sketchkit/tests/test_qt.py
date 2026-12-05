"""Tests for the Qt back end: a QtSketch paints every kind of mark on an image."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no windows pop up

try:
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
except ImportError:  # the Qt back end is optional
    QImage = None  # type: ignore[assignment,misc]

from sketchkit.fit import Fit
from sketchkit.palette import Palette
from sketchkit.sketch import XY

THEME = Palette("test", *(["#FFFFFF"] * 12 + ["#FF0000"] * 7))


@unittest.skipIf(QImage is None, "PySide6 isn't installed")
class QtSketchTests(unittest.TestCase):
    def test_it_paints_in_the_games_units(self) -> None:
        from sketchkit.qt.sketch import QtSketch

        _app = QGuiApplication.instance() or QGuiApplication([])  # (text needs one)
        image = QImage(100, 100, QImage.Format.Format_ARGB32)
        image.fill(QColor("#000000"))
        painter = QPainter(image)
        sketch = QtSketch(painter, Fit(10.0, 0.0, 0.0), THEME)
        sketch.frame(0, 0, 10, 10)
        sketch.box(2, 2, 2, 2, fill="#00FF00", radius=0.2)
        sketch.placeholder(5, 5, 2, 2, "x")
        sketch.circle(XY(8, 2), 1, line="#0000FF")
        sketch.line(XY(0, 9), XY(9, 9), colour="#0000FF")
        sketch.text(5, 1, "hi", points=sketch.points(1))
        painter.end()
        self.assertEqual(image.pixelColor(30, 30).name(), "#00ff00", "the box, 10 pixels a unit")
        self.assertEqual(sketch.pixels(3), 30.0)


if __name__ == "__main__":
    unittest.main()
