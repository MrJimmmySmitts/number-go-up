"""The Tavern by Lamplight themes: five bases, by night and day, and the stored choice."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.design import luminance
from numbergoup.palette import (
    DARK,
    DEFAULT_BASE,
    LIGHT,
    THEMES,
    Base,
    base_named,
    base_of,
    is_light,
    theme,
)


class ThemeTests(unittest.TestCase):
    def test_every_base_has_a_night_and_a_day_theme(self) -> None:
        self.assertEqual(len(THEMES), 2 * len(Base))
        for base in Base:
            night, day = theme(base, dark=True), theme(base, dark=False)
            self.assertFalse(is_light(night))
            self.assertTrue(is_light(day))
            self.assertIs(base_of(night), base)
            self.assertIs(base_of(day), base)
            self.assertLess(luminance(night.bg), luminance(day.bg))

    def test_the_bases_look_different(self) -> None:
        for dark in (True, False):
            backgrounds = {theme(base, dark=dark).bg for base in Base}
            self.assertEqual(len(backgrounds), len(Base))

    def test_every_theme_shares_the_lamp(self) -> None:
        for dark in (True, False):
            accents = {theme(base, dark=dark).primary for base in Base}
            self.assertEqual(len(accents), 1, "the same amber lamp on every base")

    def test_midnight_is_the_default(self) -> None:
        self.assertIs(DEFAULT_BASE, Base.MIDNIGHT)
        self.assertIs(LIGHT, theme(Base.MIDNIGHT, dark=False))
        self.assertIs(DARK, theme(Base.MIDNIGHT, dark=True))

    def test_a_stored_base_that_isnt_one_falls_back_to_the_default(self) -> None:
        self.assertIs(base_named("forest"), Base.FOREST)
        for odd in ("", "FOREST", "lava", None, 3, ["oak"], "oak'; DROP TABLE settings; --"):
            self.assertIs(base_named(odd), DEFAULT_BASE, repr(odd))

    def test_every_base_has_a_short_name_and_blurb(self) -> None:
        for base in Base:
            self.assertTrue(base.label[0].isupper())
            self.assertLessEqual(len(base.blurb), 24, base.blurb)


if __name__ == "__main__":
    unittest.main()
