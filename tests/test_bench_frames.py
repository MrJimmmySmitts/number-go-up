"""The frame benchmark's budgets: looser times on a Mac only, never looser sizes."""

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


class LeewayTests(unittest.TestCase):
    def test_only_a_mac_gets_more_time(self) -> None:
        self.assertEqual(bench.leeway("darwin"), bench.MAC_LEEWAY)
        self.assertGreater(bench.MAC_LEEWAY, 1.0)
        self.assertLessEqual(bench.MAC_LEEWAY, 2.0, "loose, not switched off")
        for other in ("win32", "linux"):
            self.assertEqual(bench.leeway(other), 1.0, other)

    def test_on_a_mac_a_frame_just_over_the_others_budget_passes(self) -> None:
        case = next(case for case in bench.CASES if case.name == "locks sanctum panning")
        # Just over the worst frame's budget elsewhere, as GitHub's Mac once measured.
        got = bench.Result(case.most_ms * 0.6, case.worst_budget * 1.01, case.most_kb * 0.5)
        only = [case]
        with (
            mock.patch.object(bench, "CASES", only),
            mock.patch.object(bench, "pace", return_value=bench.PACE_MS),
            mock.patch.object(bench, "measure", return_value=got),
            mock.patch("builtins.print"),
        ):
            with mock.patch.object(bench.sys, "platform", "win32"):
                self.assertEqual(bench.main([]), 1, "over budget off a Mac")
            with mock.patch.object(bench.sys, "platform", "darwin"):
                self.assertEqual(bench.main([]), 0, "within a Mac's budget")
            heavy = bench.Result(got.ms, got.worst_ms, case.most_kb * 1.5)
            with (
                mock.patch.object(bench.sys, "platform", "darwin"),
                mock.patch.object(bench, "measure", return_value=heavy),
            ):
                self.assertEqual(bench.main([]), 1, "sizes are never loosened")


if __name__ == "__main__":
    unittest.main()
