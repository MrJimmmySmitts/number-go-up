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

from numbergoup.square.arrange import (
    add,
    move,
    nearest_size,
    new_name,
    remove,
    resize,
    sizes_that_fit,
)
from numbergoup.square.layout import (
    MAX_ROWS,
    VISIBLE_ROWS,
    Layout,
    LayoutError,
    PanelKind,
    Placement,
    Size,
    make,
)

K = PanelKind

# The layout these tests change (the default before the calendar), so they don't change
# whenever the default does:
#                stats   stats   routine routine
#                board   board   journal journal
#                board   board   journal journal
#                notes   notes   taproom taproom
SQUARE = make(
    (
        Placement(K.STATS, 0, 0, Size.WIDE),
        Placement(K.ROUTINE, 2, 0, Size.WIDE),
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
        moved = move(SQUARE, "routine", 0, 1)  # Add tasks (2×1) onto the board (2×2)
        self.assertEqual(where(moved, "routine"), (0, 1, Size.WIDE))
        # The board takes Add tasks' place, which runs into the journal: the journal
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

    def test_a_copy_moves_on_its_own(self) -> None:
        layout = add(SQUARE, K.BOARD)
        moved = move(layout, "board-2", 2, 4)
        self.assertEqual(where(moved, "board-2"), (2, 4, Size.WIDE))
        self.assertEqual(where(moved, "board"), where(SQUARE, "board"), "the first stays")

    def test_a_panel_not_placed_is_refused(self) -> None:
        with self.assertRaisesRegex(LayoutError, "isn't in the Town Square"):
            move(SQUARE, "board-2", 0, 0)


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


class CopyTests(unittest.TestCase):
    def test_a_copy_goes_in_the_first_free_space_with_a_name_of_its_own(self) -> None:
        once = add(SQUARE, K.BOARD)
        self.assertEqual(where(once, "board-2"), (0, 4, Size.WIDE), "below a full screen")
        twice = add(once, K.BOARD)
        self.assertEqual(where(twice, "board-3"), (2, 4, Size.WIDE))
        quests = add(twice, K.QUESTS)
        self.assertEqual(where(quests, "taproom-2"), (0, 5, Size.WIDE))
        self.assertTrue(no_overlaps(quests))

    def test_new_names(self) -> None:
        self.assertEqual(new_name(SQUARE, K.BOARD), "board-2")
        self.assertEqual(new_name(remove(add(SQUARE, K.BOARD), "board"), K.BOARD), "board")
        gap = make([Placement(K.BOARD, 0, 0, Size.SMALL),
                    Placement(K.BOARD, 1, 0, Size.SMALL, "board-3")])  # fmt: skip
        self.assertEqual(new_name(gap, K.BOARD), "board-2", "the first number free")

    def test_a_panel_shown_once_cant_be_added_again(self) -> None:
        for kind in (K.STATS, K.JOURNAL, K.NOTES, K.ROUTINE, K.CALENDAR):
            with self.assertRaisesRegex(LayoutError, "only be shown once", msg=kind.label):
                add(add(SQUARE, kind) if kind is K.CALENDAR else SQUARE, kind)

    def test_no_room_for_a_copy(self) -> None:
        with grid_that_cannot_grow(), self.assertRaisesRegex(LayoutError, "no room left"):
            add(SQUARE, K.BOARD)

    def test_taking_a_copy_away(self) -> None:
        layout = add(SQUARE, K.BOARD)
        self.assertEqual(remove(layout, "board-2"), SQUARE)
        first_gone = remove(layout, "board")
        self.assertEqual([p.name for p in first_gone.of_kind(K.BOARD)], ["board-2"])

    def test_a_row_left_empty_by_a_removal_closes_up(self) -> None:
        layout = add(add(add(SQUARE, K.BOARD), K.BOARD), K.QUESTS)  # rows 4 and 5
        layout = remove(remove(layout, "board-2"), "board-3")
        self.assertEqual(where(layout, "taproom-2"), (0, 4, Size.WIDE))
        self.assertEqual(layout.rows, 5)

    def test_the_last_of_a_kind_stays(self) -> None:
        for name in ("board", "taproom", "stats", "journal"):
            with self.assertRaisesRegex(LayoutError, "keeps at least one", msg=name):
                remove(SQUARE, name)
        with self.assertRaisesRegex(LayoutError, "isn't in the Town Square"):
            remove(SQUARE, "board-2")


if __name__ == "__main__":
    unittest.main()
