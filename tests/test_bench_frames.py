"""The frame benchmark's budgets: on a Mac the times are shown, not budgeted; sizes count."""

from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

_spec = importlib.util.spec_from_file_location("bench_frames", ROOT / "tools" / "bench_frames.py")
assert _spec is not None and _spec.loader is not None
bench = importlib.util.module_from_spec(_spec)
sys.modules["bench_frames"] = bench  # its dataclasses look their module up
_spec.loader.exec_module(bench)


class MacTests(unittest.TestCase):
    def test_only_a_mac_leaves_the_times_out(self) -> None:
        self.assertFalse(bench.times_count("darwin"))
        for other in ("win32", "linux"):
            self.assertTrue(bench.times_count(other), other)

    def test_on_a_mac_a_slow_frame_passes_but_a_heavy_one_fails(self) -> None:
        case = next(case for case in bench.CASES if case.name == "locks sanctum panning")
        # Its worst frame well over budget, as GitHub's Macs have measured it.
        slow = bench.Result(case.most_ms * 2, case.worst_budget * 2, case.most_kb * 0.5)
        heavy = bench.Result(case.most_ms * 0.5, case.worst_budget * 0.5, case.most_kb * 1.5)
        with (
            mock.patch.object(bench, "CASES", [case]),
            mock.patch.object(bench, "pace", return_value=bench.PACE_MS),
            mock.patch("builtins.print"),
        ):
            with mock.patch.object(bench, "measure", return_value=slow) as measure:
                with mock.patch.object(bench.sys, "platform", "win32"):
                    self.assertEqual(bench.main([]), 1, "over budget off a Mac")
                self.assertEqual(measure.call_count, bench.TRIES, "tried again first")
                measure.reset_mock()
                with mock.patch.object(bench.sys, "platform", "darwin"):
                    self.assertEqual(bench.main([]), 0, "times don't count on a Mac")
                self.assertEqual(measure.call_count, 1, "and aren't tried again")
            with (
                mock.patch.object(bench, "measure", return_value=heavy),
                mock.patch.object(bench.sys, "platform", "darwin"),
            ):
                self.assertEqual(bench.main([]), 1, "sizes count everywhere")


if __name__ == "__main__":
    unittest.main()


class ScaleTests(unittest.TestCase):
    def test_a_faster_computer_shrinks_the_average_but_not_the_worst_frame(self) -> None:
        case = next(case for case in bench.CASES if case.name == "locks sanctum panning")
        # As CI's Linux runner measured it on 18 Dec: fast (0.92), one frame stalled.
        most, worst = bench.budgets(case, 0.92)
        self.assertAlmostEqual(most, case.most_ms * 0.92)
        self.assertEqual(worst, case.worst_budget)
        self.assertLess(3.19, worst)

    def test_a_slower_computer_loosens_both(self) -> None:
        case = next(case for case in bench.CASES if case.name == "locks sanctum panning")
        most, worst = bench.budgets(case, 1.4)
        self.assertAlmostEqual(most, case.most_ms * 1.4)
        self.assertAlmostEqual(worst, case.worst_budget * 1.4)
