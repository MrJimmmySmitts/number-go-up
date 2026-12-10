"""The banner themes: every background with every highlight, and reading stored choices."""

from __future__ import annotations

import unittest

from numbergoup.palette import (
    DEFAULT_BACKGROUND,
    DEFAULT_HIGHLIGHT,
    DEFAULT_THEME,
    THEMES,
    Background,
    Highlight,
    background_named,
    choices_of,
    highlight_named,
    theme,
)


class ThemeTests(unittest.TestCase):
    def test_every_background_comes_with_every_highlight(self) -> None:
        self.assertEqual(len(THEMES), len(Background) * len(Highlight))
        for background in Background:
            for highlight in Highlight:
                shown = theme(background, highlight)
                self.assertEqual(choices_of(shown), (background, highlight))
                self.assertEqual(shown.primary, highlight.colour)

    def test_backgrounds_differ_and_highlights_differ(self) -> None:
        backgrounds = {theme(b, DEFAULT_HIGHLIGHT).bg for b in Background}
        self.assertEqual(len(backgrounds), len(Background))
        self.assertEqual(len({h.colour for h in Highlight}), len(Highlight))

    def test_a_background_is_flat_steps_of_one_dark_tone(self) -> None:
        for background in Background:
            shown = theme(background, DEFAULT_HIGHLIGHT)
            steps = [int(colour[1:], 16) for colour in (shown.bg, shown.surface, shown.raised)]
            self.assertEqual(steps, sorted(steps), "the window, then panels, then cards")

    def test_the_default_is_midnight_and_gold(self) -> None:
        self.assertIs(DEFAULT_BACKGROUND, Background.MIDNIGHT)
        self.assertIs(DEFAULT_HIGHLIGHT, Highlight.GOLD)
        self.assertIs(DEFAULT_THEME, theme(Background.MIDNIGHT, Highlight.GOLD))

    def test_stored_names_are_read_safely(self) -> None:
        self.assertIs(background_named("sea"), Background.SEA)
        self.assertIs(highlight_named("ember"), Highlight.EMBER)
        for odd in ("", "lava", None, 3, ["gold"], "GOLD", "midnight'; DROP TABLE"):
            self.assertIs(background_named(odd), DEFAULT_BACKGROUND, repr(odd))
            self.assertIs(highlight_named(odd), DEFAULT_HIGHLIGHT, repr(odd))


if __name__ == "__main__":
    unittest.main()
