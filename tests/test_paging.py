"""Tests for how a carousel splits its row into pages (no toolkit needed)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.ui_qt.gallery.paging import page_of, page_offset, plan

CARD = 176
GAP = 8
PEEK = 40


class PagingTests(unittest.TestCase):
    def test_a_row_that_fits_is_one_unpaged_page(self) -> None:
        paging = plan(1000, [CARD] * 5, GAP, PEEK)
        self.assertEqual((paging.pages, paging.per_page, paging.margin), (1, 5, 0))
        self.assertFalse(paging.paged)
        self.assertEqual(plan(1000, [], GAP, PEEK).pages, 1)

    def test_pages_fit_between_the_peeks_and_are_centred(self) -> None:
        paging = plan(1000, [CARD] * 12, GAP, PEEK)
        # 920 between the peeks holds five cards (5 x 184 - 8 = 912), centred.
        self.assertEqual((paging.per_page, paging.pages, paging.focus), (5, 3, 912))
        self.assertEqual(paging.margin, PEEK + (920 - 912) // 2)
        self.assertEqual(paging.margin * 2 + paging.focus, 1000)

    def test_a_narrow_view_still_shows_one_card_a_page(self) -> None:
        paging = plan(200, [CARD] * 3, GAP, PEEK)
        self.assertEqual((paging.per_page, paging.pages), (1, 3))

    def test_offsets_bring_each_page_to_the_margin(self) -> None:
        widths = [CARD] * 10
        paging = plan(1000, widths, GAP, PEEK)
        self.assertEqual(page_offset(paging, widths, GAP, 0), 0)
        self.assertEqual(page_offset(paging, widths, GAP, 1), 5 * (CARD + GAP))
        self.assertEqual(page_offset(paging, widths, GAP, 9), 5 * (CARD + GAP), "clamped")
        self.assertEqual(page_offset(paging, widths, GAP, -1), 0)

    def test_the_page_an_item_is_on(self) -> None:
        paging = plan(1000, [CARD] * 12, GAP, PEEK)
        self.assertEqual([page_of(paging, i) for i in (0, 4, 5, 11, 99)], [0, 0, 1, 2, 2])


if __name__ == "__main__":
    unittest.main()
