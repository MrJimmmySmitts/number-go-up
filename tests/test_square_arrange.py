"""Tests for changing the Town Square's layout (numbergoup.square.arrange)."""

from __future__ import annotations

import contextlib
import os
import sys
import unittest
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checks import present

from numbergoup.square.arrange import (
    add,
    default_for,
    move,
    nearest_size,
    reflow,
    remove,
    resize,
    sizes_that_fit,
)
from numbergoup.square.layout import (
    COLUMNS,
    DEFAULT,
    MAX_ROWS,
    NARROW_COLUMNS,
    VISIBLE_ROWS,
    Layout,
    LayoutError,
    PanelKind,
    Placement,
    Size,
    columns_for,
    make,
)
from numbergoup.square.stored import parse, to_text

K = PanelKind

# The layout these tests change (an old default), so they don't change whenever the
# default does:
#                stats   stats   calendar calendar
#                board   board   journal journal
#                board   board   journal journal
#                notes   notes   taproom taproom
SQUARE = make(
    (
        Placement(K.STATS, 0, 0, Size.WIDE),
        Placement(K.CALENDAR, 2, 0, Size.WIDE),
        Placement(K.BOARD, 0, 1, Size.SQUARE),
        Placement(K.JOURNAL, 2, 1, Size.SQUARE),
        Placement(K.NOTES, 0, 3, Size.WIDE),
        Placement(K.QUESTS, 2, 3, Size.WIDE),
    )
)


def where(layout: Layout, name: str) -> tuple[int, int, Size]:
    """Return where the panel ``name`` is, and its size."""
    placement = layout.get(name)
    assert placement is not None, name
    return placement.column, placement.row, placement.size


def no_overlaps(layout: Layout) -> bool:
    """Return whether no cell is covered twice."""
    cells = [cell for p in layout for cell in p.cells()]
    return len(cells) == len(set(cells))


@contextlib.contextmanager
def grid_that_cannot_grow() -> Iterator[None]:
    """Make the grid as tall as the screen, so there's no room below it."""
    with (
        mock.patch("numbergoup.square.layout.MAX_ROWS", VISIBLE_ROWS),
        mock.patch("numbergoup.square.arrange.MAX_ROWS", VISIBLE_ROWS),
    ):
        yield


class MoveTests(unittest.TestCase):
    def test_moving_into_empty_cells(self) -> None:
        layout = resize(SQUARE, "stats", Size.SMALL)
        self.assertEqual(where(move(layout, "stats", 1, 0), "stats"), (1, 0, Size.SMALL))

    def test_dropping_on_a_panel_trades_places_and_both_keep_their_sizes(self) -> None:
        moved = move(SQUARE, "notes", 2, 3)  # notes (2×1) onto Side Quests (2×1)
        self.assertEqual(where(moved, "notes"), (2, 3, Size.WIDE))
        self.assertEqual(where(moved, "taproom"), (0, 3, Size.WIDE))

    def test_trading_with_a_bigger_panel_pushes_things_down(self) -> None:
        moved = move(SQUARE, "calendar", 0, 1)  # the Calendar (2×1) onto the board (2×2)
        self.assertEqual(where(moved, "calendar"), (0, 1, Size.WIDE))
        # The board takes the Calendar's place, which runs into the journal: the journal
        # goes down a row, into Side Quests, which goes down in turn.
        self.assertEqual(where(moved, "board"), (2, 0, Size.SQUARE))
        self.assertEqual(where(moved, "journal"), (2, 2, Size.SQUARE))
        self.assertEqual(where(moved, "taproom"), (2, 4, Size.WIDE))
        self.assertEqual(where(moved, "notes"), (0, 3, Size.WIDE), "not in the way")
        self.assertGreater(moved.rows, VISIBLE_ROWS, "the Town Square now scrolls")
        self.assertTrue(no_overlaps(moved))

    def test_moving_stays_inside_the_sides(self) -> None:
        layout = resize(SQUARE, "stats", Size.SMALL)
        self.assertEqual(where(move(layout, "stats", 9, -3), "stats")[:2], (3, 0))

    def test_moving_below_everything_makes_a_new_row(self) -> None:
        moved = move(SQUARE, "notes", 0, 4)
        self.assertEqual(where(moved, "notes"), (0, 4, Size.WIDE))
        self.assertEqual(moved.rows, 5)

    def test_a_row_left_empty_below_the_screen_closes_up(self) -> None:
        layout = move(SQUARE, "notes", 0, 4)
        self.assertEqual(layout.rows, 5, "Side Quests still in row 3")
        layout = move(layout, "taproom", 2, 4)  # row 3 now empty
        self.assertEqual(where(layout, "notes")[:2], (0, 3))
        self.assertEqual(where(layout, "taproom")[:2], (2, 3))
        self.assertEqual(layout.rows, VISIBLE_ROWS, "no scrolling past nothing")

    def test_empty_rows_on_the_screen_stay(self) -> None:
        layout = make([Placement(K.STATS, 0, 0, Size.BANNER), Placement(K.NOTES, 0, 3, Size.WIDE)])
        moved = move(layout, "notes", 2, 3)
        self.assertEqual(where(moved, "notes")[:2], (2, 3))

    def test_moving_onto_itself_changes_nothing(self) -> None:
        self.assertEqual(move(SQUARE, "board", 0, 1), SQUARE)

    def test_a_panel_not_placed_is_refused(self) -> None:
        with self.assertRaisesRegex(LayoutError, "isn't in the Town Square"):
            move(SQUARE, "budget", 0, 0)


class ResizeTests(unittest.TestCase):
    def test_growing_pushes_what_it_covers_down(self) -> None:
        grown = resize(SQUARE, "board", Size.BANNER)
        self.assertEqual(where(grown, "board"), (0, 1, Size.BANNER))
        self.assertEqual(where(grown, "journal"), (2, 2, Size.SQUARE))
        self.assertEqual(where(grown, "notes"), (0, 3, Size.WIDE))
        self.assertEqual(where(grown, "taproom"), (2, 4, Size.WIDE))
        self.assertEqual(grown.rows, 5)
        self.assertEqual(where(grown, "stats"), (0, 0, Size.WIDE), "above it, untouched")

    def test_shrinking_leaves_a_gap(self) -> None:
        shrunk = resize(SQUARE, "board", Size.SMALL)
        self.assertEqual(where(shrunk, "board"), (0, 1, Size.SMALL))
        self.assertIsNone(shrunk.at(1, 1))
        self.assertEqual(where(shrunk, "journal"), where(SQUARE, "journal"))

    def test_growing_near_the_side_slides_back_inside(self) -> None:
        layout = make([Placement(K.JOURNAL, 3, 0, Size.SMALL)])
        self.assertEqual(
            where(resize(layout, "journal", Size.SQUARE), "journal"), (2, 0, Size.SQUARE)
        )

    def test_no_room_left(self) -> None:
        with grid_that_cannot_grow():
            with self.assertRaisesRegex(LayoutError, "no room left"):
                resize(SQUARE, "notes", Size.BANNER)
            self.assertNotIn(Size.BANNER, sizes_that_fit(SQUARE, "notes"))
            self.assertIn(Size.SMALL, sizes_that_fit(SQUARE, "notes"))

    def test_the_tallest_stack_still_fits(self) -> None:
        stacked = SQUARE
        for placement in SQUARE:
            stacked = resize(stacked, placement.name, Size.LONG)
        self.assertLessEqual(stacked.rows, MAX_ROWS)

    def test_every_size_fits_the_default(self) -> None:
        self.assertEqual(sizes_that_fit(SQUARE, "board"), list(Size))

    def test_a_dragged_corner_snaps_to_the_nearest_size(self) -> None:
        self.assertIs(nearest_size(K.JOURNAL, 2, 2), Size.SQUARE, "exact")
        self.assertIs(nearest_size(K.JOURNAL, 1, 2), Size.LONG)
        self.assertIs(nearest_size(K.JOURNAL, 3, 1), Size.WIDE, "ties go to the smaller")
        self.assertIs(nearest_size(K.JOURNAL, 4, 2), Size.BANNER)
        self.assertIs(nearest_size(K.JOURNAL, 1, 4), Size.LONG)
        self.assertIs(nearest_size(K.JOURNAL, 4, 4), Size.BANNER)
        self.assertIs(nearest_size(K.JOURNAL, 0, 0), Size.SMALL)


class AddAndRemoveTests(unittest.TestCase):
    def test_a_panel_taken_away_comes_back_in_the_first_free_space(self) -> None:
        gone = remove(SQUARE, "notes")
        self.assertEqual(gone.of_kind(K.NOTES), [])
        self.assertEqual(where(gone, "taproom"), (2, 3, Size.WIDE), "the rest stay put")
        back = add(gone, K.NOTES)
        self.assertEqual(where(back, "notes"), (0, 3, Size.WIDE))
        self.assertEqual(where(add(SQUARE, K.BUDGET), "budget"), (0, 4, Size.WIDE), "below")
        self.assertTrue(no_overlaps(add(add(SQUARE, K.BUDGET), K.QUEST_BOARD)))

    def test_every_panel_can_be_taken_away(self) -> None:
        for placement in SQUARE:
            self.assertIsNone(remove(SQUARE, placement.name).get(placement.name))

    def test_a_panel_shown_cant_be_added_again(self) -> None:
        for placement in SQUARE:
            with self.assertRaisesRegex(LayoutError, "only be shown once", msg=placement.name):
                add(SQUARE, placement.kind)

    def test_no_room_to_put_one_back(self) -> None:
        with grid_that_cannot_grow(), self.assertRaisesRegex(LayoutError, "no room left"):
            add(SQUARE, K.BUDGET)

    def test_a_row_left_empty_by_a_removal_closes_up(self) -> None:
        layout = add(add(SQUARE, K.BUDGET), K.QUEST_BOARD)  # row 4
        layout = remove(remove(layout, "notes"), "taproom")
        self.assertEqual(where(layout, "budget"), (0, 3, Size.WIDE))
        self.assertEqual(layout.rows, VISIBLE_ROWS)

    def test_a_panel_not_placed_cant_be_taken_away(self) -> None:
        with self.assertRaisesRegex(LayoutError, "isn't in the Town Square"):
            remove(SQUARE, "budget")


class NarrowTests(unittest.TestCase):
    """A narrow window's layout: two columns of its own."""

    def test_the_shape_picks_the_columns(self) -> None:
        self.assertEqual(columns_for(1838, 900), COLUMNS, "a maximised monitor")
        self.assertEqual(columns_for(900, 980), NARROW_COLUMNS, "half of a 1920 monitor")
        self.assertEqual(columns_for(1210, 1150), NARROW_COLUMNS, "half of a 2560: about square")
        self.assertEqual(columns_for(1300, 620), COLUMNS, "a small laptop, maximised")
        self.assertEqual(columns_for(1199, 600), NARROW_COLUMNS, "under 1200 wide")

    def test_reflow_keeps_every_panel_in_order_within_two_columns(self) -> None:
        narrow = reflow(DEFAULT, NARROW_COLUMNS)
        self.assertEqual(narrow.columns, NARROW_COLUMNS)
        order = [p.name for p in sorted(DEFAULT, key=lambda p: (p.row, p.column))]
        self.assertEqual([p.name for p in sorted(narrow, key=lambda p: (p.row, p.column))], order)
        self.assertTrue(all(p.fits(NARROW_COLUMNS) for p in narrow))
        banner = make([Placement(K.STATS, 0, 0, Size.BANNER)])
        self.assertIs(present(reflow(banner, 2).get("stats")).size, Size.WIDE, "banner: wide")
        self.assertEqual(default_for(COLUMNS), DEFAULT)

    def test_no_panel_is_wider_than_two_columns(self) -> None:
        narrow = default_for(NARROW_COLUMNS)
        name = next(iter(narrow)).name
        with self.assertRaises(LayoutError):
            resize(narrow, name, Size.BANNER)
        self.assertNotIn(Size.BANNER, sizes_that_fit(narrow, name))
        self.assertIs(nearest_size(K.STATS, 4, 1, within=NARROW_COLUMNS), Size.WIDE)
        moved = move(narrow, name, 5, 0)
        self.assertTrue(all(p.fits(NARROW_COLUMNS) for p in moved), "kept inside")
        with self.assertRaises(LayoutError):
            make([Placement(K.STATS, 1, 0, Size.WIDE)], NARROW_COLUMNS)

    def test_stored_with_its_columns_and_never_mixed_up(self) -> None:
        narrow = default_for(NARROW_COLUMNS)
        text = to_text(narrow)
        self.assertEqual(parse(text, NARROW_COLUMNS), narrow)
        self.assertEqual(parse(text), DEFAULT, "not read as the wide layout")
        self.assertEqual(parse(to_text(DEFAULT), NARROW_COLUMNS), narrow, "nor the other way")
        self.assertNotIn("columns", to_text(DEFAULT), "the wide one is stored as before")


if __name__ == "__main__":
    unittest.main()
