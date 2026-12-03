"""Tests for working out the Tavern grid's lines (numbergoup.ui_qt.tavern.cells)."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.ui_qt.tavern.cells import index_at, spans

GAP = 10


class SpansTests(unittest.TestCase):
    def test_everything_known_is_kept(self) -> None:
        self.assertEqual(
            spans(3, [0, 40, 100], [29, 89, 149], 150, GAP), [(0, 29), (40, 89), (100, 149)]
        )

    def test_an_edge_gives_its_neighbour_across_the_gap(self) -> None:
        # A known start says where the row before it ends, and a known end where the next starts.
        result = spans(3, [0, None, 100], [29, None, 149], 150, GAP)
        self.assertEqual(result, [(0, 29), (40, 89), (100, 149)])

    def test_a_run_nothing_separates_is_shared_evenly(self) -> None:
        # One panel covers all four columns: 4 x 100 with 3 gaps of 10 = 430.
        result = spans(4, [0, None, None, None], [None, None, None, 429], 430, GAP)
        self.assertEqual(result, [(0, 99), (110, 209), (220, 319), (330, 429)])

    def test_unknown_ends_fall_back_to_the_whole_length(self) -> None:
        self.assertEqual(spans(2, [None, None], [None, None], 210, GAP), [(0, 99), (110, 209)])

    def test_index_at(self) -> None:
        edges = [(0, 99), (110, 209)]
        self.assertEqual(index_at(-5, edges, GAP), 0)
        self.assertEqual(index_at(105, edges, GAP), 0, "a gap belongs to the cell before it")
        self.assertEqual(index_at(150, edges, GAP), 1)
        self.assertEqual(index_at(999, edges, GAP), 1, "clamped to the last")


if __name__ == "__main__":
    unittest.main()
