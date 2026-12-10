"""Starting fresh: clearing every task, after a warning, then the routine survey (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMessageBox

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import FreshStartHost


def warning(count: int) -> str:
    """Return what the warning says before ``count`` tasks are cleared."""
    tasks = "1 task" if count == 1 else f"{count:,} tasks"
    return (
        f"This removes all {tasks} from Daily tasks, Weekly duties and Challenges,"
        " on this computer and on your linked phones, so you can make a new set with"
        " the routine survey.\n\n"
        "Your level, stats, XP, coin and Records stay as they are. The journal stays too."
        "\n\nThe tasks can't be brought back in one go: the survey can add any of the"
        " suggested ones again, and you can add your own."
    )


def start_fresh(host: FreshStartHost) -> bool:
    """Ask, then clear every task and open the routine survey; return whether it did."""
    count = len(host.book.tasks.states())
    if not count:
        host.open_survey()
        return False
    box = QMessageBox(host.dialog_parent())
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Start fresh")
    box.setText("Clear every task and start a new set?")
    box.setInformativeText(warning(count))
    clear = box.addButton("Clear tasks and start the survey", QMessageBox.ButtonRole.AcceptRole)
    keep = box.addButton("Keep my tasks", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(keep)
    box.exec()
    if box.clickedButton() is not clear:
        return False
    cleared = host.call(host.book.tasks.clear_all)
    if cleared is None:
        return False
    host.say(f"Cleared {cleared:,} tasks. Pick the ones that fit your routine now.")
    host.open_survey()
    return True
