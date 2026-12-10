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

from numbergoup.square.arrange import add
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
    def test_the_default_fills_one_screen_with_the_calendar_budget_and_quests_below(self) -> None:
        self.assertEqual([p.kind for p in DEFAULT].count(K.BOARD), 1)
        self.assertEqual({p.kind for p in DEFAULT}, set(PanelKind) - SET_ASIDE)
        self.assertEqual(DEFAULT.rows, VISIBLE_ROWS + 2, "Calendar, Budget, Quest Board below")
        cells = [cell for p in DEFAULT for cell in p.cells()]
        self.assertEqual(len(cells), COLUMNS * VISIBLE_ROWS + 6, "every cell used once")
        self.assertEqual(len(set(cells)), len(cells))
        self.assertEqual(where(DEFAULT, "calendar"), (0, VISIBLE_ROWS, Size.WIDE))
        self.assertEqual(where(DEFAULT, "budget"), (2, VISIBLE_ROWS, Size.WIDE))
        self.assertEqual(where(DEFAULT, "stats"), (0, 0, Size.WIDE))
        self.assertEqual(where(DEFAULT, "board"), (0, 1, Size.SQUARE))
        self.assertEqual(where(DEFAULT, "taproom"), (2, 3, Size.WIDE))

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

    def test_which_panels_can_be_placed_again(self) -> None:
        self.assertEqual({k for k in PanelKind if k.repeatable}, {K.BOARD, K.QUESTS})
        self.assertEqual(K.BOARD.label, "Adventurer's Board")

    def test_a_placement_is_named_after_its_kind_unless_named(self) -> None:
        self.assertEqual(Placement(K.QUESTS, 0, 0, Size.SMALL).name, "taproom")
        self.assertEqual(Placement(K.BOARD, 0, 0, Size.SMALL, "board-2").name, "board-2")

    def test_make_refuses_overlaps_and_the_edges(self) -> None:
        stats = Placement(K.STATS, 0, 0, Size.BANNER)
        with self.assertRaisesRegex(LayoutError, "cover Character"):
            make([stats, Placement(K.JOURNAL, 3, 0, Size.SMALL)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 3, 0, Size.WIDE)])
        with self.assertRaisesRegex(LayoutError, "doesn't fit"):
            make([Placement(K.JOURNAL, 0, MAX_ROWS, Size.SMALL)])

    def test_make_refuses_names_that_are_bad_or_taken(self) -> None:
        for name in ("Board", "2nd", "board two", "board;drop", "x" * 25, "-board"):
            with self.assertRaisesRegex(LayoutError, "name of its own", msg=name):
                make([Placement(K.BOARD, 0, 0, Size.SMALL, name)])
        with self.assertRaisesRegex(LayoutError, "name of its own"):
            make([Placement(K.BOARD, 0, 0, Size.SMALL, "b"),
                  Placement(K.QUESTS, 1, 0, Size.SMALL, "b")])  # fmt: skip
        with self.assertRaisesRegex(LayoutError, "name of its own"):  # placed twice
            make([Placement(K.STATS, 0, 0, Size.SMALL), Placement(K.STATS, 1, 0, Size.SMALL)])

    def test_a_panel_shown_once_goes_by_its_own_name(self) -> None:
        with self.assertRaisesRegex(LayoutError, "its own name"):
            make([Placement(K.STATS, 0, 0, Size.SMALL, "stats-2")])
        with self.assertRaisesRegex(LayoutError, "its own name"):
            make([Placement(K.JOURNAL, 0, 0, Size.SMALL, "board")])

    def test_copies_of_a_repeatable_panel(self) -> None:
        layout = make([Placement(K.BOARD, 0, 0, Size.WIDE),
                       Placement(K.BOARD, 2, 0, Size.WIDE, "board-2")])  # fmt: skip
        self.assertEqual([p.name for p in layout.of_kind(K.BOARD)], ["board", "board-2"])
        self.assertEqual(layout.of_kind(K.NOTES), [])
        self.assertIsNone(layout.get("board-3"))

    def test_rows_grow_with_the_panels(self) -> None:
        layout = make([Placement(K.JOURNAL, 0, 5, Size.SQUARE)])
        self.assertEqual(layout.rows, 7)


class StoredTests(unittest.TestCase):
    def test_stored_and_read_back(self) -> None:
        self.assertEqual(parse(to_text(DEFAULT)), DEFAULT)
        copies = add(add(DEFAULT, K.BOARD), K.QUESTS)
        self.assertEqual(parse(to_text(copies)), copies, "copies keep their names")
        self.assertEqual(json.loads(to_text(DEFAULT))["format"], 3)

    def test_the_old_task_panels_become_three_boards(self) -> None:
        layout = parse(format_2(OLD_DEFAULT))
        boards = layout.of_kind(K.BOARD)
        self.assertEqual([p.name for p in boards], ["daily", "duties", "challenges"])
        self.assertEqual(where(layout, "daily"), (0, 1, Size.SQUARE), "each kept its place")
        self.assertEqual(where(layout, "duties"), (0, 3, Size.WIDE))
        self.assertEqual(where(layout, "challenges"), (2, 3, Size.WIDE))
        self.assertEqual(where(layout, "taproom"), (2, 0, Size.SMALL))
        self.assertEqual(layout.get("taproom").kind, K.QUESTS)  # type: ignore[union-attr]
        self.assertEqual(len(list(layout)), len(OLD_DEFAULT) + 3, "Calendar, Budget, Quests added")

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

    def test_a_missing_kind_gets_a_name_still_free(self) -> None:
        board = {"panel": "board", "name": "taproom", "column": 0, "row": 0, "size": "small"}
        layout = parse(format_3([board]))
        self.assertEqual(layout.get("taproom").kind, K.BOARD)  # type: ignore[union-attr]
        self.assertEqual([p.name for p in layout.of_kind(K.QUESTS)], ["taproom-2"])

    def test_anything_broken_hostile_or_old_reads_as_the_default(self) -> None:
        good = {"panel": "board", "name": "board", "column": 0, "row": 0, "size": "wide"}
        too_many = [dict(good, name=f"b{n}", row=n % MAX_ROWS) for n in range(49)]
        texts = [
            None, "", "not json", "[]", "{}", 42,
            json.dumps({"format": 1, "panels": [
                {"panel": "stats", "column": 0, "row": 0, "size": "banner"}]}),
            json.dumps({"format": 4, "panels": [good]}),
            format_2([("nope", 0, 0, "wide")]),
            format_2([("daily", 0, 0, "tall")]),
            format_3([{k: v for k, v in good.items() if k != "name"}]),
            format_3([dict(good, name="'; DROP TABLE settings; --")]),
            format_3([dict(good, name=["board"])]),
            format_3([dict(good, column="0; 1")]),
            format_3([dict(good, row=-1)]),
            format_3([good, good]),
            format_3([dict(good, panel="stats", name="board")]),
            format_3(too_many),
            json.dumps({"format": 3, "panels": "board"}),
        ]  # fmt: skip
        for text in texts:
            self.assertEqual(parse(text), DEFAULT, text)


if __name__ == "__main__":
    unittest.main()
