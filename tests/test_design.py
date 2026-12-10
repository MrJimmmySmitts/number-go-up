"""The design system's tokens: the grid, the type scale, window sizes and contrast."""

from __future__ import annotations

import unittest

from sketchkit.palette import Palette

from numbergoup.design import (
    AA_LARGE,
    AA_TEXT,
    CORNERS,
    DISPLAY,
    GRID,
    HEADLINE,
    SMALLEST_TEXT,
    SPACING,
    TYPE_SCALE,
    WindowSize,
    contrast,
    roles,
    window_size,
)
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.palette import THEMES as ALL_THEMES
from numbergoup.palette import rarity_colour, stat_colour, tint

THEMES: tuple[Palette, ...] = tuple(ALL_THEMES.values())  # every base, night and day


def text_colours(palette: Palette) -> dict[str, str]:
    """Return the colours text is written in, by role."""
    r = roles(palette)
    return {
        "text": r.text,
        "muted": r.muted,
        "accent_text": r.accent_text,
        "danger": r.danger,
        "success": r.success,
        "warning": r.warning,
        "special": r.special,
    }


def surfaces(palette: Palette) -> dict[str, str]:
    """Return the backgrounds text is written on, by role."""
    r = roles(palette)
    return {
        "bg": r.bg,
        "surface": r.surface,
        "raised": r.raised,
        "field": r.field,
        "hover": r.hover,
    }


class TokenTests(unittest.TestCase):
    def test_spacing_and_corners_sit_on_the_4px_grid(self) -> None:
        for value in SPACING:
            self.assertEqual(value % GRID, 0, value)
        for value in CORNERS[:-1]:
            self.assertEqual(value % GRID, 0, value)

    def test_the_type_scale_runs_largest_first_and_nothing_is_tiny(self) -> None:
        sizes = [role.size for role in TYPE_SCALE]
        self.assertEqual(min(sizes), SMALLEST_TEXT)
        self.assertGreaterEqual(SMALLEST_TEXT, 11)
        self.assertEqual(sizes[0], max(sizes))

    def test_only_display_and_headlines_are_serif(self) -> None:
        serif = [role for role in TYPE_SCALE if role.serif]
        self.assertEqual(serif, [DISPLAY, HEADLINE])

    def test_window_sizes_follow_material_3(self) -> None:
        cases = {
            360: WindowSize.COMPACT,
            599: WindowSize.COMPACT,
            600: WindowSize.MEDIUM,
            839: WindowSize.MEDIUM,
            840: WindowSize.EXPANDED,
            1199: WindowSize.EXPANDED,
            1200: WindowSize.LARGE,
            1599: WindowSize.LARGE,
            1600: WindowSize.EXTRA_LARGE,
            2560: WindowSize.EXTRA_LARGE,
        }
        for width, size in cases.items():
            with self.subTest(width=width):
                self.assertEqual(window_size(width), size)

    def test_contrast_matches_wcag(self) -> None:
        self.assertAlmostEqual(contrast("#000000", "#FFFFFF"), 21.0)
        self.assertAlmostEqual(contrast("#777777", "#777777"), 1.0)
        self.assertAlmostEqual(contrast("#767676", "#FFFFFF"), 4.54, places=2)


class ContrastTests(unittest.TestCase):
    """Every colour used for text can be read on every surface it is written on (AA)."""

    def check(self, colour: str, backgrounds: dict[str, str], least: float, what: str) -> None:
        for where, background in backgrounds.items():
            with self.subTest(what=what, on=where):
                self.assertGreaterEqual(
                    contrast(colour, background), least, f"{what} {colour} on {where}"
                )

    def test_text_roles_read_on_every_surface(self) -> None:
        for palette in THEMES:
            for name, colour in text_colours(palette).items():
                self.check(colour, surfaces(palette), AA_TEXT, f"{palette.name} {name}")

    def test_selected_containers_keep_their_text_readable(self) -> None:
        for palette in THEMES:
            r = roles(palette)
            soft = {"accent_soft": r.accent_soft}
            for name in ("text", "muted", "accent_text"):
                self.check(getattr(r, name), soft, AA_TEXT, f"{palette.name} {name}")

    def test_text_on_fills_reads(self) -> None:
        for palette in THEMES:
            r = roles(palette)
            self.check(r.on_accent, {"accent": r.accent}, AA_TEXT, f"{palette.name} on_accent")
            self.check(r.on_danger, {"danger_fill": r.danger_fill}, AA_TEXT, f"{palette.name}")

    def test_status_colours_read_on_their_own_tints(self) -> None:
        for palette in THEMES:
            r = roles(palette)
            for name in ("danger", "success", "warning", "special", "accent_text"):
                colour = getattr(r, name)
                self.check(
                    colour, {"tint": tint(colour, palette)}, AA_TEXT, f"{palette.name} {name}"
                )

    def test_rarity_names_read_on_cards(self) -> None:
        for palette in THEMES:
            cards = {"surface": palette.surface, "field": palette.field, "hover": palette.hover}
            for rarity in Rarity:
                colour = rarity_colour(rarity, palette)
                self.check(colour, cards, AA_TEXT, f"{palette.name} {rarity.name}")

    def test_stat_colours_read_as_labels_and_show_as_emblems(self) -> None:
        for palette in THEMES:
            for skill in Skill:
                colour = stat_colour(skill, palette)
                self.check(colour, surfaces(palette), AA_TEXT, f"{palette.name} {skill.name}")

    def test_the_accent_shows_as_an_outline_and_faint_still_shows(self) -> None:
        # The accent marks what is selected (a tab's outline, a focus ring): non-text
        # contrast, 3:1. faint is for tracks and disabled things, so it only has to show.
        for palette in THEMES:
            accent = roles(palette).accent
            self.assertGreaterEqual(contrast(accent, palette.surface), AA_LARGE, palette.name)
            self.assertGreater(contrast(palette.faint, palette.surface), 1.8, palette.name)

    def test_reward_chips_and_toasts_read_on_their_fills(self) -> None:
        # XP and coin chips, and the level-up and rare-loot toasts, write on_primary
        # on the accent, the coin's amber, or an Epic or Legendary colour.
        for palette in THEMES:
            fills = {"accent": palette.primary, "coin": palette.amber}
            for rarity in (Rarity.EPIC, Rarity.LEGENDARY):
                fills[rarity.name] = rarity_colour(rarity, palette)
            self.check(palette.on_primary, fills, AA_TEXT, palette.name)


if __name__ == "__main__":
    unittest.main()
