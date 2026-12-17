"""Tests for the spotlight tour's stops (numbergoup.wording.tour)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.square.layout import PanelKind
from numbergoup.wording.tour import BAR_STOPS, STOPS, step_text, stops_for


class StopsTests(unittest.TestCase):
    def test_every_panel_and_bar_part_has_one_stop(self) -> None:
        keys = [stop.key for stop in STOPS]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(set(keys), {kind.key for kind in PanelKind} | BAR_STOPS)

    def test_the_tour_starts_on_the_tasks_and_ends_on_mini_view(self) -> None:
        self.assertEqual(STOPS[0].key, "board")
        self.assertEqual(STOPS[-1].key, "mini")

    def test_a_panel_taken_away_is_passed_over(self) -> None:
        placed = {kind.key for kind in PanelKind} - {"budget"}
        keys = [stop.key for stop in stops_for(placed)]
        self.assertNotIn("budget", keys)
        self.assertEqual(len(keys), len(STOPS) - 1)

    def test_the_bar_is_toured_with_no_panels(self) -> None:
        self.assertEqual({stop.key for stop in stops_for([])}, BAR_STOPS)

    def test_an_unknown_key_makes_no_stop(self) -> None:
        self.assertEqual(stops_for(["nowhere"]), stops_for([]))

    def test_step_text_counts_from_one(self) -> None:
        self.assertEqual(step_text(0, 13), "1 of 13")
        self.assertEqual(step_text(12, 13), "13 of 13")

    def test_every_stop_says_something(self) -> None:
        for stop in STOPS:
            self.assertTrue(stop.title and stop.text, stop.key)


if __name__ == "__main__":
    unittest.main()
