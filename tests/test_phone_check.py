"""Tests for the phone build check (``ui_mobile.check``), run here on the desktop."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.ui_mobile import check
from numbergoup.vault import ScryptCost

QUICK = ScryptCost(n=2**10)  # cheap scrypt, for speed


class PhoneCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name)

    def tearDown(self) -> None:
        self._dir.cleanup()

    def run_check(self) -> list[check.CheckResult]:
        return list(check.run_checks(self.folder, cost=QUICK))

    def test_every_step_passes_first_time_and_after(self) -> None:
        first = self.run_check()
        self.assertEqual([r.name for r in first], [name for name, _step in check.STEPS])
        self.assertTrue(all(r.ok for r in first), first)
        self.assertIn("Made", first[2].detail)
        again = self.run_check()
        self.assertTrue(all(r.ok for r in again), again)
        self.assertIn("Unlocked", again[2].detail)
        self.assertEqual(len(check.ProfileStore(self.folder).profiles()), 1)

    def test_a_failing_step_stops_the_check(self) -> None:
        def broken(_run: object) -> str:
            raise RuntimeError("no luck")

        steps = [check.STEPS[0], ("Broken", broken), *check.STEPS[1:]]
        with mock.patch.object(check, "STEPS", steps):
            results = self.run_check()
        self.assertEqual([r.ok for r in results], [True, False])
        self.assertEqual(results[-1].detail, "RuntimeError: no luck")

    def test_the_check_never_uses_the_desktop_profiles(self) -> None:
        with mock.patch.dict(os.environ, {check.PHONE_STORAGE_VARIABLE: ""}):
            self.assertEqual(
                check.check_data_dir(), Path(tempfile.gettempdir()) / "numbergoup-phone-check"
            )
        with mock.patch.dict(os.environ, {check.PHONE_STORAGE_VARIABLE: "/data/app"}):
            self.assertEqual(check.check_data_dir(), Path("/data/app") / "NumberGoUp")


if __name__ == "__main__":
    unittest.main()
