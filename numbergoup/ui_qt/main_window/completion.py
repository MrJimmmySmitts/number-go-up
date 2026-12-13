"""Completing a held task (see ui_qt.hold): log it, then show what it earned.

A duty missed earlier in the week can be done late: holding it asks first, and if
it's done, it counts for the day it was missed, with its full XP and coin.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QMessageBox

from numbergoup.ui_qt.rewards import reward
from numbergoup.wording.late import late_question

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from numbergoup.ui_qt.hold import HoldTarget
    from numbergoup.ui_qt.host import CompletionHost

CELEBRATE_DELAY_MS = 250


def complete_held(host: CompletionHost, page: QWidget, target: HoldTarget) -> None:
    """Log ``target``'s task and float its reward up over ``page``."""
    origin = target.orb.mapTo(page, QPoint(target.orb.width() + 6, -2))
    if target.late and not do_late(page, target.task.title, target.late):
        host.refresh()  # not now: put the card back as it was
        return
    outcome = host.call(host.book.tasks.log, target.task.id)
    if outcome is None:
        host.refresh()  # it failed: put the card back as it was
        return
    reward(page, origin, outcome, host.colours, host.sounds, celebrate_after_ms=CELEBRATE_DELAY_MS)


def do_late(page: QWidget, title: str, late: str) -> bool:
    """Ask whether to do ``title`` now, missed (``late``: "was due Monday"); return the answer."""
    heading, question = late_question(title, late)
    answer = QMessageBox.question(
        page,
        heading,
        question,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Yes,
    )
    return answer == QMessageBox.StandardButton.Yes
