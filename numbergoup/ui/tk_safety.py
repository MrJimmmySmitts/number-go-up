"""Make destroying a widget also cancel its pending ``after()`` jobs.

tkinter names each callback after the callable's memory address plus its
name (``after()`` jobs share the ``<lambda>`` naming with bind handlers).
When a widget is destroyed, tkinter deletes its callbacks but leaves any
``after()`` job it scheduled queued in Tcl, still pointing at the old name.
If a new callback is later created at the same address, it gets that same
name, and the stale job then calls it with no arguments: a key handler
expecting an event fails with "missing 1 required positional argument".

:func:`install` patches ``tkinter.Misc.destroy`` once so a widget's queued
jobs are cancelled along with its callbacks.
"""

from __future__ import annotations

import contextlib
import tkinter as tk

_INSTALLED_FLAG = "_numbergoup_cancels_after_jobs"


def install() -> None:
    """Cancel a widget's queued ``after()`` jobs whenever it's destroyed. Safe to call twice."""
    original = tk.Misc.destroy
    if getattr(original, _INSTALLED_FLAG, False):
        return

    def destroy(self: tk.Misc) -> None:
        cancel_pending_jobs(self)
        original(self)

    setattr(destroy, _INSTALLED_FLAG, True)
    destroy.__doc__ = original.__doc__
    tk.Misc.destroy = destroy  # type: ignore[method-assign]


def cancel_pending_jobs(self: tk.Misc) -> int:
    """Cancel queued ``after()`` jobs that would call one of this widget's callbacks.

    Returns how many were cancelled.
    """
    commands = getattr(self, "_tclCommands", None)
    if not commands:
        return 0
    names = set(commands)
    cancelled = 0
    with contextlib.suppress(tk.TclError):
        for job in self.tk.splitlist(self.tk.call("after", "info")):
            with contextlib.suppress(tk.TclError):
                script = self.tk.splitlist(self.tk.call("after", "info", job))[0]
                if str(script) in names:
                    self.tk.call("after", "cancel", job)
                    cancelled += 1
    return cancelled
