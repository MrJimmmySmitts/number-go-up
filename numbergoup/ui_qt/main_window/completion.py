"""Completing a held task (see ui_qt.hold): log it, then show what it earned."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint

from numbergoup.ui_qt.rewards import reward

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from numbergoup.ui_qt.hold import HoldTarget
    from numbergoup.ui_qt.host import CompletionHost

CELEBRATE_DELAY_MS = 250


def complete_held(host: CompletionHost, page: QWidget, target: HoldTarget) -> None:
    """Log ``target``'s task and float its reward up over ``page``."""
    origin = target.orb.mapTo(page, QPoint(target.orb.width() + 6, -2))
    outcome = host.call(host.book.tasks.log, target.task.id)
    if outcome is None:
        host.refresh()  # it failed: put the card back as it was
        return
    reward(page, origin, outcome, host.colours, host.sounds, celebrate_after_ms=CELEBRATE_DELAY_MS)
