"""The Animations levels: how long things animate, what may move, and reading the setting."""

from __future__ import annotations

import unittest

from numbergoup.motion import (
    LONG_MS,
    MEDIUM_MS,
    SHORT_MS,
    Motion,
    duration,
    motion_named,
    moves,
)


class MotionTests(unittest.TestCase):
    def test_the_tokens_run_short_to_long(self) -> None:
        self.assertLess(SHORT_MS, MEDIUM_MS)
        self.assertLess(MEDIUM_MS, LONG_MS)

    def test_full_keeps_each_duration(self) -> None:
        for ms in (SHORT_MS, MEDIUM_MS, LONG_MS):
            self.assertEqual(duration(ms, Motion.FULL), ms)

    def test_reduced_makes_everything_short(self) -> None:
        self.assertEqual(duration(LONG_MS, Motion.REDUCED), SHORT_MS)
        self.assertEqual(duration(100, Motion.REDUCED), 100)

    def test_off_shows_the_end_at_once(self) -> None:
        for ms in (SHORT_MS, MEDIUM_MS, LONG_MS):
            self.assertEqual(duration(ms, Motion.OFF), 0)

    def test_only_full_lets_things_move(self) -> None:
        self.assertTrue(moves(Motion.FULL))
        self.assertFalse(moves(Motion.REDUCED))
        self.assertFalse(moves(Motion.OFF))

    def test_stored_levels_are_read_safely(self) -> None:
        self.assertIs(motion_named("off", Motion.FULL), Motion.OFF)
        for odd in ("", "OFF", "none", None, 0, ["off"], "off'; DROP TABLE settings"):
            self.assertIs(motion_named(odd, Motion.REDUCED), Motion.REDUCED, repr(odd))

    def test_each_level_has_a_name(self) -> None:
        self.assertEqual([m.label for m in Motion], ["Full", "Reduced", "Off"])


if __name__ == "__main__":
    unittest.main()
