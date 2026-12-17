"""Tests for folding Town Square panels: what's stored, and where the panels go."""

from __future__ import annotations

import unittest

from numbergoup.square.fold import MOST_FOLDS, Place, fold_places, folded_of, to_stored, toggled
from numbergoup.square.layout import DEFAULT, PanelKind, Placement, Size, make

ROW = 100
GAP = 10
BAR = 30
KNOWN = [kind.key for kind in PanelKind]


def places(layout=DEFAULT, folded=()):  # type: ignore[no-untyped-def]
    return fold_places(
        layout, set(folded), row_height=ROW, spacing=GAP, folded_height=lambda _name: BAR
    )


class StoredFoldTests(unittest.TestCase):
    def test_folds_are_toggled_and_stored_sorted(self) -> None:
        folded = toggled(frozenset(), "journal")
        folded = toggled(folded, "board")
        self.assertEqual(to_stored(folded), ["board", "journal"])
        self.assertEqual(toggled(folded, "board"), {"journal"})

    def test_damaged_settings_read_as_nothing_folded(self) -> None:
        self.assertEqual(folded_of(["board", "journal"], KNOWN), {"board", "journal"})
        for damaged in (None, "board", {"board": 1}, ["board"] * (MOST_FOLDS + 1), 7):
            self.assertEqual(folded_of(damaged, KNOWN), frozenset(), repr(damaged)[:40])
        mixed = ["board", 3, None, "x" * 500, "nonsense", "'; DROP TABLE settings; --"]
        self.assertEqual(folded_of(mixed, KNOWN), {"board"}, "only known keys are kept")


class FoldPlacesTests(unittest.TestCase):
    def test_nothing_folded_is_the_grid(self) -> None:
        step = ROW + GAP
        for placement in DEFAULT:
            rows = placement.size.rows
            expected = Place(placement.row * step, rows * ROW + (rows - 1) * GAP)
            self.assertEqual(places()[placement.name], expected, placement.name)

    def test_the_panels_below_a_folded_one_rise_in_its_columns_only(self) -> None:
        before, after = places(), places(folded=["board"])  # the Bounty Board: columns 0-1
        board = before["board"]
        self.assertEqual(after["board"], Place(board.top, BAR))
        gave_back = board.height - BAR
        for name in ("notes", "calendar"):  # under it
            self.assertEqual(after[name].top, before[name].top - gave_back, name)
        for name in ("journal", "taproom", "budget", "stats", "quest-board"):
            self.assertEqual(after[name], before[name], f"{name} isn't under it")

    def test_a_wide_panel_rises_only_as_far_as_both_its_columns(self) -> None:
        layout = make(
            (
                Placement(PanelKind.STATS, 0, 0, Size.SMALL),
                Placement(PanelKind.JOURNAL, 1, 0, Size.SMALL),
                Placement(PanelKind.BOARD, 0, 1, Size.WIDE),
            )
        )
        before = places(layout)
        after = places(layout, folded=["stats"])  # only column 0 gave room back
        self.assertEqual(after["board"], before["board"], "it would run into the Journal")
        both = places(layout, folded=["stats", "journal"])
        self.assertEqual(both["board"].top, BAR + GAP)

    def test_an_empty_cell_stays_empty(self) -> None:
        layout = make(
            (
                Placement(PanelKind.STATS, 0, 0, Size.SMALL),
                Placement(PanelKind.JOURNAL, 0, 2, Size.SMALL),
            )
        )
        after = places(layout, folded=["stats"])
        self.assertEqual(after["journal"].top, 2 * (ROW + GAP) - (ROW - BAR), "the gap stays")

    def test_panels_never_overlap(self) -> None:
        names = [placement.name for placement in DEFAULT]
        for count in range(1 << len(names)):
            folded = [name for bit, name in enumerate(names) if count >> bit & 1]
            found = places(folded=folded)
            for one in DEFAULT:
                for other in DEFAULT:
                    if one is other or not _side_by_side(one, other):
                        continue
                    a, b = found[one.name], found[other.name]
                    self.assertTrue(a.bottom <= b.top or b.bottom <= a.top, (folded, one, other))


def _side_by_side(one: Placement, other: Placement) -> bool:
    """Return whether two placements share a column."""
    return (
        one.column < other.column + other.size.columns
        and other.column < one.column + one.size.columns
    )
