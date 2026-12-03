"""Tests for the Tavern's layout model (numbergoup.tavern)."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.tavern import (
    COLUMNS,
    DEFAULT,
    ROWS,
    LayoutError,
    PanelKind,
    Placement,
    Size,
    make,
    move,
    nearest_size,
    parse,
    resize,
    sizes_that_fit,
)

K = PanelKind


class LayoutTests(unittest.TestCase):
    def test_the_default_shows_every_panel_within_the_grid(self) -> None:
        self.assertEqual({p.kind for p in DEFAULT}, set(PanelKind))
        self.assertTrue(all(p.fits_grid for p in DEFAULT))
        self.assertEqual(DEFAULT.get(K.STATS), Placement(K.STATS, 0, 0, Size.BANNER))

    def test_every_kind_can_take_some_sizes_and_each_size_fits_the_grid(self) -> None:
        for kind in PanelKind:
            self.assertTrue(kind.sizes, kind)
        for size in Size:
            self.assertLessEqual(size.columns, COLUMNS)
            self.assertLessEqual(size.rows, ROWS)

    def test_make_refuses_overlaps_repeats_bad_sizes_and_the_edge(self) -> None:
        stats = Placement(K.STATS, 0, 0, Size.BANNER)
        with self.assertRaisesRegex(LayoutError, "cover Character"):
            make([stats, Placement(K.JOURNAL, 3, 0, Size.TILE)])
        with self.assertRaisesRegex(LayoutError, "twice"):
            make([stats, Placement(K.STATS, 0, 1, Size.BANNER)])
        with self.assertRaisesRegex(LayoutError, "can't be Tile"):
            make([Placement(K.DAILY, 0, 0, Size.TILE)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 3, 0, Size.WIDE)])

    def test_stored_and_read_back(self) -> None:
        self.assertEqual(parse(DEFAULT.to_text()), DEFAULT)
        changed = resize(DEFAULT, K.STATS, Size.HALF_BANNER)
        self.assertEqual(parse(changed.to_text()), changed)

    def test_anything_broken_reads_as_the_default(self) -> None:
        for text in (None, "", "not json", "[]", '{"format": 99, "panels": []}',
                     json.dumps({"format": 1, "panels": [{"panel": "nope"}]}),
                     json.dumps({"format": 1, "panels": [
                         {"panel": "daily", "column": 0, "row": 0, "size": "tile"}]})):  # fmt: skip
            self.assertEqual(parse(text), DEFAULT, text)

    def test_panels_can_be_left_out(self) -> None:
        layout = parse(json.dumps({"format": 1, "panels": [
            {"panel": "journal", "column": 0, "row": 0, "size": "full"}]}))  # fmt: skip
        self.assertEqual([p.kind for p in layout], [K.JOURNAL])
        self.assertIsNone(layout.get(K.NOTES))


class MoveAndResizeTests(unittest.TestCase):
    def test_moving_into_empty_cells(self) -> None:
        layout = resize(DEFAULT, K.STATS, Size.HALF_BANNER)
        moved = move(layout, K.STATS, 2, 0)
        self.assertEqual(moved.get(K.STATS), Placement(K.STATS, 2, 0, Size.HALF_BANNER))

    def test_dropping_on_a_panel_of_the_same_size_swaps_them(self) -> None:
        moved = move(DEFAULT, K.DAILY, 2, 4)  # onto Notes, also Wide
        self.assertEqual(moved.get(K.DAILY), Placement(K.DAILY, 2, 4, Size.WIDE))
        self.assertEqual(moved.get(K.NOTES), Placement(K.NOTES, 0, 1, Size.WIDE))

    def test_moving_stays_in_the_grid(self) -> None:
        layout = resize(DEFAULT, K.STATS, Size.HALF_BANNER)
        self.assertEqual(move(layout, K.STATS, 9, -3).get(K.STATS).column, 2)  # type: ignore[union-attr]

    def test_no_room_is_refused(self) -> None:
        with self.assertRaisesRegex(LayoutError, "no room for Bullet journal"):
            move(DEFAULT, K.JOURNAL, 1, 2)  # covers Daily, Duties and Challenges

    def test_resizing(self) -> None:
        with self.assertRaisesRegex(LayoutError, "no room to make Daily tasks Large"):
            resize(DEFAULT, K.DAILY, Size.LARGE)
        with self.assertRaisesRegex(LayoutError, "can't be Banner"):
            resize(DEFAULT, K.JOURNAL, Size.BANNER)
        self.assertEqual(sizes_that_fit(DEFAULT, K.DUTIES), [Size.HALF_BANNER])
        self.assertEqual(sizes_that_fit(DEFAULT, K.STATS), [Size.HALF_BANNER, Size.BANNER])

    def test_a_dragged_corner_snaps_to_the_nearest_allowed_size(self) -> None:
        self.assertIs(nearest_size(K.JOURNAL, 2, 2), Size.WIDE, "exact")
        self.assertIs(nearest_size(K.JOURNAL, 2, 4), Size.LARGE, "ties go to the smaller")
        self.assertIs(nearest_size(K.JOURNAL, 1, 6), Size.COLUMN)
        self.assertIs(nearest_size(K.DAILY, 1, 1), Size.WIDE, "never smaller than allowed")
        self.assertIs(nearest_size(K.STATS, 3, 1), Size.HALF_BANNER)
        self.assertIs(nearest_size(K.STATS, 4, 3), Size.BANNER)

    def test_growing_near_the_edge_slides_back_into_the_grid(self) -> None:
        layout = make([Placement(K.JOURNAL, 3, 3, Size.TILE)])
        self.assertEqual(
            resize(layout, K.JOURNAL, Size.HALF).get(K.JOURNAL),
            Placement(K.JOURNAL, 2, 1, Size.HALF),
        )


if __name__ == "__main__":
    unittest.main()
