"""Tests that destroying a widget cancels its pending after() jobs (see ui/tk_safety.py)."""

from __future__ import annotations

import os
import sys
import tkinter as tk
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.ui import tk_safety


def queued(root: tk.Misc) -> set[str]:
    """Return the command names of every queued after() job."""
    return {
        str(root.tk.splitlist(root.tk.call("after", "info", job))[0])
        for job in root.tk.splitlist(root.tk.call("after", "info"))
    }


class AfterJobTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        tk_safety.install()
        self.errors: list[str] = []
        self.root.report_callback_exception = lambda exc, val, _tb: self.errors.append(
            f"{exc.__name__}: {val}"
        )

    def tearDown(self) -> None:
        self.root.destroy()

    def test_destroying_a_widget_cancels_its_jobs(self) -> None:
        widget = tk.Frame(self.root)
        widget.after(60_000, lambda: None)
        widget.after_idle(lambda: None)
        self.assertEqual(len(queued(self.root)), 2)
        widget.destroy()
        self.assertEqual(queued(self.root), set(), "stale jobs would call reused callback names")

    def test_destroying_a_parent_cancels_its_childrens_jobs(self) -> None:
        parent = tk.Frame(self.root)
        child = tk.Canvas(parent)
        child.after(60_000, lambda: None)
        parent.destroy()
        self.assertEqual(queued(self.root), set())

    def test_other_widgets_keep_their_jobs(self) -> None:
        doomed, kept = tk.Frame(self.root), tk.Frame(self.root)
        doomed.after(60_000, lambda: None)
        kept.after(60_000, lambda: None)
        doomed.destroy()
        self.assertEqual(len(queued(self.root)), 1)
        kept.destroy()

    def test_jobs_that_ran_are_unaffected(self) -> None:
        ran: list[int] = []
        widget = tk.Frame(self.root)
        widget.after(1, lambda: ran.append(1))
        self.root.after(30, self.root.quit)
        self.root.mainloop()
        widget.destroy()
        self.assertEqual(ran, [1])
        self.assertEqual(self.errors, [])

    def test_installing_twice_patches_once(self) -> None:
        tk_safety.install()
        patched = tk.Misc.destroy
        tk_safety.install()
        self.assertIs(tk.Misc.destroy, patched)


if __name__ == "__main__":
    unittest.main()
