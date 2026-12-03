"""Syncing by itself on the phone: when it runs, and never two at once."""

from __future__ import annotations

import os
import unittest
from collections.abc import Callable

os.environ.setdefault("NUMBERGOUP_SILENT", "1")

from numbergoup.domain.errors import UserError
from numbergoup.sync.session import SyncResult
from numbergoup.ui_mobile.autosync import AutoSync

RESULT = SyncResult("0123456789abcdef", "Desktop", sent=1, received=2, rejected=0)


class FakeTimer:
    def __init__(self, timers: list[FakeTimer], seconds: float, work: Callable[[], None]) -> None:
        self.seconds = seconds
        self.work = work
        self.started = self.cancelled = False
        timers.append(self)

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        if self.started and not self.cancelled:
            self.work()


class AutoSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.timers: list[FakeTimer] = []
        self.waiting: list[Callable[[], None]] = []  # work "on another thread", run by hand
        self.calls = 0
        self.outcomes: list[tuple[str, bool]] = []
        self.problem: Exception | None = None

        def sync() -> SyncResult:
            self.calls += 1
            if self.problem is not None:
                raise self.problem
            return RESULT

        self.auto = AutoSync(
            sync,
            done=lambda _result, asked: self.outcomes.append(("done", asked)),
            failed=lambda error, asked: self.outcomes.append((str(error), asked)),
            delay=5.0,
            timer=lambda seconds, work: FakeTimer(self.timers, seconds, work),
            start=self.waiting.append,
        )

    def run_waiting(self) -> None:
        while self.waiting:
            self.waiting.pop(0)()

    def test_changes_wait_and_a_burst_syncs_once(self) -> None:
        self.auto.soon()
        self.auto.soon()
        self.auto.soon()
        self.assertEqual(self.calls, 0, "it waits")
        self.assertEqual([t.cancelled for t in self.timers], [True, True, False])
        self.assertEqual(self.timers[-1].seconds, 5.0)
        self.timers[-1].fire()
        self.run_waiting()
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.outcomes, [("done", False)])

    def test_asking_now_cancels_the_wait(self) -> None:
        self.auto.soon()
        self.auto.now(asked=True)
        self.run_waiting()
        self.assertTrue(self.timers[0].cancelled)
        self.assertEqual(self.outcomes, [("done", True)])

    def test_asking_during_a_sync_runs_one_more_after_it(self) -> None:
        self.auto.now()
        self.assertTrue(self.auto.running)
        self.auto.now()
        self.auto.now(asked=True)
        self.assertEqual(len(self.waiting), 1, "never two at once")
        self.run_waiting()
        self.assertEqual(self.calls, 2, "the asks during it make one more")
        self.assertEqual(self.outcomes, [("done", False), ("done", True)])
        self.assertFalse(self.auto.running)

    def test_problems_are_reported_with_whether_it_was_asked(self) -> None:
        self.problem = UserError("Couldn't find the computer.")
        self.auto.now()
        self.run_waiting()
        self.auto.now(asked=True)
        self.run_waiting()
        self.assertEqual(
            self.outcomes,
            [("Couldn't find the computer.", False), ("Couldn't find the computer.", True)],
        )
        self.assertFalse(self.auto.running, "a problem doesn't leave it stuck")

    def test_flush_syncs_only_when_changes_are_waiting(self) -> None:
        self.auto.flush()
        self.run_waiting()
        self.assertEqual(self.calls, 0)
        self.auto.soon()
        self.auto.flush()
        self.run_waiting()
        self.assertEqual(self.calls, 1)

    def test_after_stopping_nothing_runs_or_reports(self) -> None:
        self.auto.now()
        self.auto.soon()
        self.auto.stop()
        self.auto.now()
        self.run_waiting()
        self.assertEqual(self.calls, 1, "the running one finishes")
        self.assertEqual(self.outcomes, [], "but isn't reported")
        self.assertTrue(self.timers[0].cancelled)


if __name__ == "__main__":
    unittest.main()
