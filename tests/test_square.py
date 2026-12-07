"""Tests for the Town Square's layout model (numbergoup.square)."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.square import (
    COLUMNS,
    DEFAULT,
    MAX_ROWS,
    VISIBLE_ROWS,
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


def where(layout, kind: PanelKind) -> tuple[int, int, Size]:  # type: ignore[no-untyped-def]
    placement = layout.get(kind)
    assert placement is not None
    return placement.column, placement.row, placement.size


class LayoutTests(unittest.TestCase):
    def test_the_default_fills_one_screen_with_every_panel(self) -> None:
        self.assertEqual({p.kind for p in DEFAULT}, set(PanelKind))
        self.assertEqual(DEFAULT.rows, VISIBLE_ROWS, "no scrolling to start with")
        cells = [cell for p in DEFAULT for cell in p.cells()]
        self.assertEqual(len(cells), COLUMNS * VISIBLE_ROWS, "every cell used once")
        self.assertEqual(where(DEFAULT, K.STATS), (0, 0, Size.WIDE))
        self.assertEqual(where(DEFAULT, K.QUESTS), (2, 0, Size.SMALL))
        self.assertEqual(where(DEFAULT, K.ROUTINE), (3, 0, Size.SMALL))

    def test_the_sizes_and_their_names(self) -> None:
        self.assertEqual(
            [(s.label, s.dimensions) for s in Size],
            [("Small", "1×1"), ("Wide", "2×1"), ("Long", "1×2"), ("Banner", "4×1"),
             ("Square", "2×2")],
        )  # fmt: skip
        self.assertTrue(Size.WIDE.short and not Size.WIDE.narrow)
        self.assertTrue(Size.SMALL.short and Size.SMALL.narrow)
        self.assertFalse(Size.SQUARE.short or Size.SQUARE.narrow)
        self.assertTrue(Size.LONG.narrow and not Size.LONG.short)
        for kind in PanelKind:
            self.assertEqual(kind.sizes, tuple(Size), "every panel can take every size")

    def test_make_refuses_overlaps_repeats_and_the_edges(self) -> None:
        stats = Placement(K.STATS, 0, 0, Size.BANNER)
        with self.assertRaisesRegex(LayoutError, "cover Character"):
            make([stats, Placement(K.JOURNAL, 3, 0, Size.SMALL)])
        with self.assertRaisesRegex(LayoutError, "twice"):
            make([stats, Placement(K.STATS, 0, 1, Size.BANNER)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 3, 0, Size.WIDE)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 0, MAX_ROWS, Size.SMALL)])

    def test_rows_grow_with_the_panels(self) -> None:
        layout = make([Placement(K.JOURNAL, 0, 5, Size.SQUARE)])
        self.assertEqual(layout.rows, 7)

    def test_stored_and_read_back(self) -> None:
        self.assertEqual(parse(DEFAULT.to_text()), DEFAULT)
        changed = resize(DEFAULT, K.STATS, Size.WIDE)
        self.assertEqual(parse(changed.to_text()), changed)

    def test_anything_broken_or_old_reads_as_the_default(self) -> None:
        old = json.dumps({"format": 1, "panels": [
            {"panel": "stats", "column": 0, "row": 0, "size": "banner"}]})  # fmt: skip
        for text in (None, "", "not json", "[]", old,
                     json.dumps({"format": 2, "panels": [{"panel": "nope"}]}),
                     json.dumps({"format": 2, "panels": [
                         {"panel": "daily", "column": 0, "row": 0, "size": "tall"}]}),
                     ):  # fmt: skip
            self.assertEqual(parse(text), DEFAULT, text)

    def test_panels_added_since_a_layout_was_saved_are_put_in(self) -> None:
        layout = parse(json.dumps({"format": 2, "panels": [
            {"panel": "journal", "column": 0, "row": 0, "size": "long"}]}))  # fmt: skip
        self.assertEqual({p.kind for p in layout}, set(PanelKind))
        self.assertEqual(where(layout, K.JOURNAL), (0, 0, Size.LONG), "kept where it was")
        self.assertEqual(where(layout, K.STATS), (1, 0, Size.WIDE), "first free space")
        saved = [p for p in DEFAULT if p.kind not in (K.QUESTS, K.ROUTINE)]  # from before them
        older = parse(json.dumps({"format": 2, "panels": [
            {"panel": p.kind.key, "column": p.column, "row": p.row, "size": p.size.key}
            for p in saved]}))  # fmt: skip
        self.assertEqual(where(older, K.QUESTS), (2, 0, Size.WIDE), "its space was free")
        self.assertEqual(where(older, K.ROUTINE), (0, 4, Size.WIDE), "no room: below the rest")

    def test_the_taproom_saved_before_is_side_quests_now(self) -> None:
        layout = parse(json.dumps({"format": 2, "panels": [
            {"panel": "taproom", "column": 1, "row": 2, "size": "square"}]}))  # fmt: skip
        self.assertEqual(where(layout, K.QUESTS), (1, 2, Size.SQUARE))
        self.assertEqual(K.QUESTS.label, "Side Quests")


class MoveTests(unittest.TestCase):
    def test_moving_into_empty_cells(self) -> None:
        layout = resize(DEFAULT, K.STATS, Size.WIDE)
        self.assertEqual(where(move(layout, K.STATS, 2, 0), K.STATS), (2, 0, Size.WIDE))

    def test_dropping_on_a_panel_trades_places_and_both_keep_their_sizes(self) -> None:
        moved = move(DEFAULT, K.DUTIES, 2, 1)  # Weekly duties (2×1) onto the journal (2×1)
        self.assertEqual(where(moved, K.DUTIES), (2, 1, Size.WIDE))
        self.assertEqual(where(moved, K.JOURNAL), (0, 3, Size.WIDE))

    def test_trading_with_a_bigger_panel_pushes_things_down(self) -> None:
        moved = move(DEFAULT, K.JOURNAL, 0, 1)  # the journal (2×1) onto Daily tasks (2×2)
        self.assertEqual(where(moved, K.JOURNAL), (0, 1, Size.WIDE))
        # Daily tasks takes the journal's place, which runs into Notes: Notes goes down a
        # row, into Challenges, which goes down in turn.
        self.assertEqual(where(moved, K.DAILY), (2, 1, Size.SQUARE))
        self.assertEqual(where(moved, K.NOTES)[:2], (2, 3))
        self.assertEqual(where(moved, K.CHALLENGES)[:2], (2, 4))
        self.assertGreater(moved.rows, 4, "the Town Square now scrolls")
        cells = [cell for p in moved for cell in p.cells()]
        self.assertEqual(len(cells), len(set(cells)), "nothing overlaps")

    def test_moving_stays_inside_the_sides(self) -> None:
        layout = resize(DEFAULT, K.STATS, Size.WIDE)
        self.assertEqual(where(move(layout, K.STATS, 9, -3), K.STATS)[:2], (2, 0))

    def test_moving_below_everything_makes_a_new_row(self) -> None:
        moved = move(DEFAULT, K.NOTES, 0, 4)
        self.assertEqual(where(moved, K.NOTES), (0, 4, Size.WIDE))
        self.assertEqual(moved.rows, 5)

    def test_a_row_left_empty_below_the_screen_closes_up(self) -> None:
        layout = move(DEFAULT, K.DUTIES, 0, 4)
        self.assertEqual(layout.rows, 5, "challenges still in row 3")
        layout = move(layout, K.CHALLENGES, 2, 4)  # row 3 now empty
        self.assertEqual(where(layout, K.DUTIES)[:2], (0, 3))
        self.assertEqual(where(layout, K.CHALLENGES)[:2], (2, 3))
        self.assertEqual(layout.rows, VISIBLE_ROWS, "no scrolling past nothing")

    def test_empty_rows_on_the_screen_stay(self) -> None:
        layout = make([Placement(K.STATS, 0, 0, Size.BANNER), Placement(K.NOTES, 0, 3, Size.WIDE)])
        moved = move(layout, K.NOTES, 2, 3)
        self.assertEqual(where(moved, K.NOTES)[:2], (2, 3))

    def test_moving_onto_itself_changes_nothing(self) -> None:
        self.assertEqual(move(DEFAULT, K.DAILY, 0, 1), DEFAULT)


class ResizeTests(unittest.TestCase):
    def test_growing_pushes_what_it_covers_down(self) -> None:
        grown = resize(DEFAULT, K.DAILY, Size.BANNER)
        self.assertEqual(where(grown, K.DAILY), (0, 1, Size.BANNER))
        self.assertEqual(where(grown, K.JOURNAL), (2, 2, Size.WIDE))
        self.assertEqual(where(grown, K.NOTES), (2, 3, Size.WIDE))
        self.assertEqual(where(grown, K.CHALLENGES), (2, 4, Size.WIDE))
        self.assertEqual(grown.rows, 5)
        self.assertEqual(where(grown, K.STATS), (0, 0, Size.WIDE), "above it, untouched")

    def test_shrinking_leaves_a_gap(self) -> None:
        shrunk = resize(DEFAULT, K.DAILY, Size.SMALL)
        self.assertEqual(where(shrunk, K.DAILY), (0, 1, Size.SMALL))
        self.assertIsNone(shrunk.at(1, 1))
        self.assertEqual(where(shrunk, K.JOURNAL), where(DEFAULT, K.JOURNAL))

    def test_growing_near_the_side_slides_back_inside(self) -> None:
        layout = make([Placement(K.JOURNAL, 3, 0, Size.SMALL)])
        self.assertEqual(
            where(resize(layout, K.JOURNAL, Size.SQUARE), K.JOURNAL), (2, 0, Size.SQUARE)
        )

    def test_no_room_left(self) -> None:
        with mock.patch("numbergoup.square.MAX_ROWS", VISIBLE_ROWS):  # a grid that can't grow
            with self.assertRaisesRegex(LayoutError, "no room left"):
                resize(DEFAULT, K.NOTES, Size.BANNER)
            self.assertNotIn(Size.BANNER, sizes_that_fit(DEFAULT, K.NOTES))
            self.assertIn(Size.SMALL, sizes_that_fit(DEFAULT, K.NOTES))

    def test_the_tallest_stack_still_fits(self) -> None:
        stacked = DEFAULT
        for kind in PanelKind:
            stacked = resize(stacked, kind, Size.LONG)
        self.assertLessEqual(stacked.rows, MAX_ROWS)

    def test_every_size_fits_the_default(self) -> None:
        self.assertEqual(sizes_that_fit(DEFAULT, K.DUTIES), list(Size))

    def test_a_dragged_corner_snaps_to_the_nearest_size(self) -> None:
        self.assertIs(nearest_size(K.JOURNAL, 2, 2), Size.SQUARE, "exact")
        self.assertIs(nearest_size(K.JOURNAL, 1, 2), Size.LONG)
        self.assertIs(nearest_size(K.JOURNAL, 3, 1), Size.WIDE, "ties go to the smaller")
        self.assertIs(nearest_size(K.JOURNAL, 4, 2), Size.BANNER)
        self.assertIs(nearest_size(K.JOURNAL, 1, 4), Size.LONG)
        self.assertIs(nearest_size(K.JOURNAL, 4, 4), Size.BANNER)
        self.assertIs(nearest_size(K.JOURNAL, 0, 0), Size.SMALL)


if __name__ == "__main__":
    unittest.main()
