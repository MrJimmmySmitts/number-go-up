"""Tests for the phone's kept list rows (``SteadyRows``), which keep a list's place."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft

    from numbergoup.ui_mobile.views.steady_rows import SteadyRows
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]


@unittest.skipIf(ft is None, "Flet isn't installed")
class SteadyRowsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.view = ft.ListView()
        self.rows = SteadyRows(self.view)

    def contents(self) -> list[object]:
        return [row.content for row in self.view.controls]  # type: ignore[attr-defined]

    def test_a_redraw_keeps_the_rows_and_changes_whats_in_them(self) -> None:
        first = [ft.Text("a"), ft.Text("b"), ft.Text("c")]
        self.rows.show(first)
        rows = list(self.view.controls)
        self.assertEqual(self.contents(), first)
        again = [ft.Text("A"), first[1], ft.Text("C")]
        self.rows.show(again)
        self.assertEqual(self.view.controls, rows)
        self.assertTrue(all(a is b for a, b in zip(self.view.controls, rows, strict=True)))
        self.assertEqual(self.contents(), again)

    def test_fewer_drop_from_the_end_and_more_are_added(self) -> None:
        self.rows.show([ft.Text(str(n)) for n in range(5)])
        top = list(self.view.controls[:2])
        self.rows.show([ft.Text("x"), ft.Text("y")])
        self.assertEqual(len(self.view.controls), 2)
        self.assertTrue(all(a is b for a, b in zip(self.view.controls, top, strict=True)))
        self.rows.show([ft.Text(str(n)) for n in range(4)])
        self.assertEqual(len(self.view.controls), 4)
        self.assertIs(self.view.controls[0], top[0])
        self.rows.show([])
        self.assertEqual(self.view.controls, [])

    def test_a_list_filled_by_something_else_is_refused(self) -> None:
        self.view.controls = [ft.Text("not a kept row")]
        with self.assertRaises(TypeError):
            self.rows.show([ft.Text("a")])


if __name__ == "__main__":
    unittest.main()
