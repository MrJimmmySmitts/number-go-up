"""The desktop's shared stylesheets keep to the design system (docs/design.md)."""

from __future__ import annotations

import re
import unittest

from numbergoup.design import CORNERS, SMALLEST_TEXT, TYPE_SCALE
from numbergoup.palette import DARK, LIGHT

try:
    from numbergoup.ui_qt.style import (
        budget_stylesheet,
        calendar_stylesheet,
        games_stylesheet,
        square_stylesheet,
        stylesheet,
    )
except ImportError:  # the Qt UI is optional
    stylesheet = None  # type: ignore[assignment]

FONT = re.compile(r"font-size: ?(\d+(?:\.\d+)?)(pt|px)")
RADIUS = re.compile(r"border-radius: ?(\d+)px")
SIZES = {role.size for role in TYPE_SCALE}


@unittest.skipIf(stylesheet is None, "PySide6 isn't installed")
class StylesheetTests(unittest.TestCase):
    def sheets(self) -> dict[str, str]:
        """Return every shared stylesheet, in both themes, by name."""
        found = {}
        for palette in (LIGHT, DARK):
            for build in (
                stylesheet,
                budget_stylesheet,
                calendar_stylesheet,
                games_stylesheet,
                square_stylesheet,
            ):
                found[f"{build.__name__} ({palette.name})"] = build(palette)
        return found

    def test_text_is_sized_from_the_type_scale_in_pixels(self) -> None:
        for name, sheet in self.sheets().items():
            for value, unit in FONT.findall(sheet):
                with self.subTest(sheet=name, size=f"{value}{unit}"):
                    self.assertEqual(unit, "px", "points scale with the screen's dots per inch")
                    self.assertGreaterEqual(float(value), SMALLEST_TEXT)
                    self.assertIn(round(float(value)), SIZES)

    def test_corners_come_from_the_corner_sizes(self) -> None:
        for name, sheet in self.sheets().items():
            for value in RADIUS.findall(sheet):
                with self.subTest(sheet=name, corner=value):
                    self.assertIn(int(value), CORNERS)


if __name__ == "__main__":
    unittest.main()
