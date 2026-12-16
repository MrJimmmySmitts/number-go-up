"""Tests for where windows sit: stored places, keeping them on screen, Mini view's docking."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.window_place import (
    MAX_COORDINATE,
    SNAP_DISTANCE,
    Dock,
    Place,
    dock_for,
    docked,
    fit,
    relative,
)

AREA = (1920, 0, 1920, 1040)
"""A second monitor to the right of the first, less its taskbar."""


class PlaceTests(unittest.TestCase):
    def test_a_place_is_stored_and_read_back(self) -> None:
        place = Place("\\\\.\\DISPLAY2", 960, 0, 960, 1040, maximised=False)
        self.assertEqual(Place.from_text(place.to_text()), place)

    def test_a_damaged_place_reads_as_none(self) -> None:
        damaged: list[object] = [
            None,
            "",
            "not json",
            "[]",
            '{"screen": "A", "rect": [0, 0, 10], "maximised": false}',
            '{"screen": "A", "rect": [0, 0, 0, 10], "maximised": false}',
            '{"screen": "A", "rect": [0, 0, 10, 10], "maximised": "yes"}',
            '{"screen": "A", "rect": [true, 0, 10, 10], "maximised": false}',
            '{"screen": "A", "rect": [0.5, 0, 10, 10], "maximised": false}',
            f'{{"screen": "A", "rect": [{MAX_COORDINATE + 1}, 0, 10, 10], "maximised": false}}',
            '{"screen": 7, "rect": [0, 0, 10, 10], "maximised": false}',
            "x" * 1000,
        ]
        for text in damaged:
            with self.subTest(text=text):
                self.assertIsNone(Place.from_text(text))

    def test_relative_to_the_work_area(self) -> None:
        self.assertEqual(relative((2880, 100, 960, 900), AREA), (960, 100, 960, 900))

    def test_a_place_is_kept_inside_the_work_area(self) -> None:
        self.assertEqual(fit((960, 0, 960, 1040), AREA), (2880, 0, 960, 1040), "fits as it is")
        self.assertEqual(fit((1500, -50, 960, 900), AREA), (2880, 0, 960, 900), "moved in")
        self.assertEqual(fit((0, 0, 3000, 2000), AREA), (1920, 0, 1920, 1040), "shrunk to fit")
        self.assertEqual(
            fit((0, 0, 300, 300), AREA, least=(400, 420)), (1920, 0, 400, 420), "never too small"
        )


class DockTests(unittest.TestCase):
    def test_let_go_near_a_side_it_docks_there(self) -> None:
        width = 380
        left = (AREA[0] + SNAP_DISTANCE, 200, width, 700)
        right = (AREA[0] + AREA[2] - width - 5, 200, width, 700)
        middle = (AREA[0] + 600, 200, width, 700)
        self.assertIs(dock_for(left, AREA), Dock.LEFT)
        self.assertIs(dock_for(right, AREA), Dock.RIGHT)
        self.assertIs(dock_for(middle, AREA), Dock.FREE)
        self.assertIs(dock_for((AREA[0] - 100, 0, width, 700), AREA), Dock.LEFT, "even past it")

    def test_docked_is_flush_to_its_edge_at_the_same_height(self) -> None:
        frame = (AREA[0] + 20, 200, 380, 700)
        self.assertEqual(docked(frame, AREA, Dock.LEFT), (1920, 200, 380, 700))
        self.assertEqual(docked(frame, AREA, Dock.RIGHT), (3460, 200, 380, 700))
        self.assertEqual(docked(frame, AREA, Dock.FREE), frame)

    def test_an_older_corner_keeps_its_side(self) -> None:
        self.assertIs(Dock.from_stored("top_left"), Dock.LEFT)
        self.assertIs(Dock.from_stored("bottom_right"), Dock.RIGHT)
        self.assertIs(Dock.from_stored("right"), Dock.RIGHT)
        self.assertIs(Dock.from_stored("free"), Dock.FREE)
        self.assertIs(Dock.from_stored(None), Dock.FREE)


if __name__ == "__main__":
    unittest.main()
