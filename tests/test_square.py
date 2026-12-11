"""Tests for the Town Square's layout as values, and as stored (numbergoup.square)."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.square.arrange import add, remove
from numbergoup.square.layout import (
    COLUMNS,
    DEFAULT,
    MAX_ROWS,
    SET_ASIDE,
    VISIBLE_ROWS,
    Layout,
    LayoutError,
    PanelKind,
    Placement,
    Size,
    make,
)
from numbergoup.square.stored import parse, to_text

K = PanelKind

OLD_DEFAULT = [  # the default layout of format 2, before the Adventurer's Board
    ("stats", 0, 0, "wide"), ("taproom", 2, 0, "small"), ("routine", 3, 0, "small"),
    ("daily", 0, 1, "square"), ("journal", 2, 1, "wide"), ("notes", 2, 2, "wide"),
    ("duties", 0, 3, "wide"), ("challenges", 2, 3, "wide"),
]  # fmt: skip


def where(layout: Layout, name: str) -> tuple[int, int, Size]:
    """Return where the panel ``name`` is, and its size."""
    placement = layout.get(name)
    assert placement is not None, name
    return placement.column, placement.row, placement.size


def format_2(panels: list[tuple[str, int, int, str]]) -> str:
    """Return ``panels`` stored as format 2 did."""
    return json.dumps({"format": 2, "panels": [
        {"panel": key, "column": column, "row": row, "size": size}
        for key, column, row, size in panels]})  # fmt: skip


def format_3(panels: list[dict[str, object]]) -> str:
    """Return ``panels`` stored in format 3."""
    return json.dumps({"format": 3, "panels": panels})


class LayoutTests(unittest.TestCase):
    def test_the_default_fills_one_screen_with_the_calendar_and_budget_below(self) -> None:
        self.assertEqual([p.kind for p in DEFAULT].count(K.BOARD), 1)
        self.assertEqual({p.kind for p in DEFAULT}, set(PanelKind) - SET_ASIDE)
        self.assertEqual(DEFAULT.rows, VISIBLE_ROWS + 1, "Calendar and Coffers below")
        cells = [cell for p in DEFAULT for cell in p.cells()]
        self.assertEqual(len(cells), COLUMNS * (VISIBLE_ROWS + 1), "every cell used once")
        self.assertEqual(len(set(cells)), len(cells))
        self.assertEqual(where(DEFAULT, "calendar"), (0, VISIBLE_ROWS, Size.WIDE))
        self.assertEqual(where(DEFAULT, "budget"), (2, VISIBLE_ROWS, Size.WIDE))
        self.assertEqual(where(DEFAULT, "stats"), (0, 0, Size.WIDE))
        self.assertEqual(where(DEFAULT, "quest-board"), (2, 0, Size.WIDE))
        self.assertEqual(where(DEFAULT, "board"), (0, 1, Size.SQUARE))
        self.assertEqual(where(DEFAULT, "taproom"), (2, 3, Size.WIDE))

    def test_the_sizes_and_their_names(self) -> None:
        self.assertEqual(
            [(s.label, s.dimensions) for s in Size],
            [("Small", "1×1"), ("Wide", "2×1"), ("Long", "1×2"), ("Banner", "4×1"),
             ("Square", "2×2")],
        )  # fmt: skip
        self.assertTrue(Size.WIDE.short and Size.SMALL.short)
        self.assertFalse(Size.SQUARE.short or Size.LONG.short)
        for kind in PanelKind:
            self.assertEqual(kind.sizes, tuple(Size), "every panel can take every size")

    def test_the_panels_and_their_names(self) -> None:
        self.assertEqual(K.BOARD.label, "Bounty Board")
        self.assertEqual(K.JOURNAL.label, "Journal")
        self.assertNotIn("routine", {k.key for k in PanelKind}, "Add tasks is the board's now")
        self.assertEqual(Placement(K.QUESTS, 0, 0, Size.SMALL).name, "taproom")

    def test_make_refuses_overlaps_and_the_edges(self) -> None:
        stats = Placement(K.STATS, 0, 0, Size.BANNER)
        with self.assertRaisesRegex(LayoutError, "cover Character"):
            make([stats, Placement(K.JOURNAL, 3, 0, Size.SMALL)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 3, 0, Size.WIDE)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 0, MAX_ROWS, Size.SMALL)])

    def test_each_panel_is_placed_once_by_its_own_name(self) -> None:
        with self.assertRaisesRegex(LayoutError, "only be shown once"):
            make([Placement(K.STATS, 0, 0, Size.SMALL), Placement(K.STATS, 1, 0, Size.SMALL)])
        for name in ("stats-2", "board", "'; DROP TABLE settings; --"):
            with self.assertRaisesRegex(LayoutError, "its own name", msg=name):
                make([Placement(K.STATS, 0, 0, Size.SMALL, name)])
        layout = make([Placement(K.BOARD, 0, 0, Size.WIDE)])
        self.assertEqual([p.name for p in layout.of_kind(K.BOARD)], ["board"])
        self.assertEqual(layout.of_kind(K.NOTES), [])

    def test_rows_grow_with_the_panels(self) -> None:
        layout = make([Placement(K.JOURNAL, 0, 5, Size.SQUARE)])
        self.assertEqual(layout.rows, 7)


class StoredTests(unittest.TestCase):
    def test_stored_and_read_back(self) -> None:
        self.assertEqual(parse(to_text(DEFAULT)), DEFAULT)
        stored = json.loads(to_text(DEFAULT))
        self.assertEqual(stored["format"], 4)
        self.assertEqual(stored["seen"], [k.key for k in PanelKind])

    def test_a_panel_taken_away_stays_away(self) -> None:
        without = remove(DEFAULT, "journal")
        self.assertEqual(parse(to_text(without)), without)
        self.assertEqual(add(without, K.JOURNAL).of_kind(K.JOURNAL)[0].size, Size.WIDE)

    def test_a_panel_new_since_it_was_saved_is_put_in(self) -> None:
        stored = json.loads(to_text(remove(DEFAULT, "journal")))
        stored["seen"].remove("journal")  # as if the journal were new since
        self.assertEqual(len(parse(json.dumps(stored)).of_kind(K.JOURNAL)), 1)

    def test_the_old_task_panels_become_one_board(self) -> None:
        layout = parse(format_2(OLD_DEFAULT))
        self.assertEqual(len(layout.of_kind(K.BOARD)), 1)
        self.assertEqual(where(layout, "board"), (0, 1, Size.SQUARE), "the first one's place")
        self.assertEqual(where(layout, "taproom"), (2, 0, Size.SMALL))
        self.assertNotIn("routine", {p.name for p in layout}, "Add tasks is gone")

    def test_copies_from_format_3_are_dropped(self) -> None:
        board = {"panel": "board", "name": "board", "column": 0, "row": 0, "size": "small"}
        copy = dict(board, name="board-2", column=1)
        layout = parse(format_3([board, copy, dict(board, panel="routine", column=2)]))
        self.assertEqual(len(layout.of_kind(K.BOARD)), 1)
        self.assertEqual(where(layout, "board"), (0, 0, Size.SMALL), "the first one kept")
        self.assertNotIn("routine", {p.name for p in layout})

    def test_panels_added_since_a_layout_was_saved_are_put_in(self) -> None:
        layout = parse(format_2([("journal", 0, 0, "long")]))
        self.assertEqual({p.kind for p in layout}, set(PanelKind) - SET_ASIDE)
        self.assertEqual(where(layout, "journal"), (0, 0, Size.LONG), "kept where it was")
        self.assertEqual(where(layout, "stats"), (1, 0, Size.WIDE), "first free space")
        self.assertEqual(where(layout, "board"), (1, 1, Size.WIDE))

    def test_nothing_is_set_aside_now(self) -> None:
        self.assertEqual(SET_ASIDE, frozenset())
        layout = parse(to_text(make([Placement(K.BUDGET, 2, 0, Size.SMALL)])))
        self.assertEqual(where(layout, "budget"), (2, 0, Size.SMALL), "kept where it was")

    @mock.patch("numbergoup.square.arrange.SET_ASIDE", frozenset({K.BUDGET}))
    def test_panels_set_aside_are_taken_out_and_never_added(self) -> None:
        saved = to_text(make([Placement(K.CALENDAR, 0, 0, Size.SQUARE),
                              Placement(K.BUDGET, 2, 0, Size.SMALL),
                              Placement(K.JOURNAL, 3, 0, Size.SMALL)]))  # fmt: skip
        layout = parse(saved)
        self.assertEqual(layout.of_kind(K.BUDGET), [])
        self.assertEqual(where(layout, "journal"), (3, 0, Size.SMALL), "the rest stay put")
        self.assertEqual(where(layout, "calendar"), (0, 0, Size.SQUARE), "back on the square")
        with self.assertRaisesRegex(LayoutError, "set aside"):
            add(DEFAULT, K.BUDGET)

    def test_stored_names_never_matter(self) -> None:
        board = {"panel": "board", "name": "'; DROP TABLE settings; --", "column": 0, "row": 0,
                 "size": "small"}  # fmt: skip
        layout = parse(format_3([board]))
        self.assertEqual(where(layout, "board"), (0, 0, Size.SMALL))

    def test_anything_broken_hostile_or_old_reads_as_the_default(self) -> None:
        good = {"panel": "board", "name": "board", "column": 0, "row": 0, "size": "wide"}
        too_many = [dict(good, name=f"b{n}", row=n % MAX_ROWS) for n in range(49)]
        texts = [
            None, "", "not json", "[]", "{}", 42,
            json.dumps({"format": 1, "panels": [
                {"panel": "stats", "column": 0, "row": 0, "size": "banner"}]}),
            json.dumps({"format": 5, "panels": [good]}),
            json.dumps({"format": 4, "panels": {"board": good}}),
            format_2([("nope", 0, 0, "wide")]),
            format_2([("daily", 0, 0, "tall")]),
            format_3([dict(good, column="0; 1")]),
            format_3([dict(good, row=-1)]),
            format_3([dict(good, panel="'; DROP TABLE settings; --")]),
            format_3(too_many),
            json.dumps({"format": 3, "panels": "board"}),
        ]  # fmt: skip
        for text in texts:
            self.assertEqual(parse(text), DEFAULT, text)


if __name__ == "__main__":
    unittest.main()
