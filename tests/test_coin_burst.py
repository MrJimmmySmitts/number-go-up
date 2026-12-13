"""Tests for the coin burst's paths and picture (no toolkit)."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.coin_burst import COIN_SIZE, FADE_FROM, coin_paths, coin_png, place, reach
from numbergoup.wording.moments import Coins


class CoinBurstTests(unittest.TestCase):
    def test_a_burst_is_the_same_each_time_and_as_many_as_asked(self) -> None:
        self.assertEqual(coin_paths(Coins.MANY), coin_paths(Coins.MANY))
        self.assertEqual(len(coin_paths(Coins.FEW)), Coins.FEW)
        self.assertEqual(coin_paths(0), [])

    def test_a_coin_springs_up_then_falls_back_past_its_start(self) -> None:
        distance = reach(Coins.FEW)
        for path in coin_paths(Coins.FEW):
            start = place(path, 0.0, distance)
            self.assertEqual((start.x, start.y, start.opacity), (0.0, 0.0, 1.0))
            self.assertLess(place(path, 0.4, distance).y, 0, "up first (y grows downward)")
            self.assertGreater(place(path, 1.0, distance).y, 0, "then down past where it began")
            self.assertLessEqual(abs(place(path, 1.0, distance).x), distance)

    def test_it_fades_only_at_the_end_and_turns_as_it_goes(self) -> None:
        path = coin_paths(1)[0]
        self.assertEqual(place(path, FADE_FROM, 100).opacity, 1.0)
        self.assertEqual(place(path, 1.0, 100).opacity, 0.0)
        widths = {round(place(path, t / 10, 100).width) for t in range(11)}
        self.assertGreater(len(widths), 2, "it turns over")
        self.assertTrue(all(COIN_SIZE / 4 <= w <= COIN_SIZE for w in widths))
        self.assertEqual(place(path, 2.0, 100), place(path, 1.0, 100), "t is kept to 0..1")

    def test_a_shower_reaches_further(self) -> None:
        self.assertGreater(reach(Coins.SHOWER), reach(Coins.MANY))

    def test_the_coin_is_a_png_of_its_size(self) -> None:
        data = coin_png()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        self.assertEqual((width, height), (COIN_SIZE, COIN_SIZE))


if __name__ == "__main__":
    unittest.main()
