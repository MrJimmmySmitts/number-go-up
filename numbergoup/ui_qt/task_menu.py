"""A task's right-click menu: undo, pin, schedule, rarity, stats, category, rename, delete."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QInputDialog, QMenu, QMessageBox

from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY, WEEKDAY_NAMES
from numbergoup.domain.skills import Skill
from numbergoup.domain.tasks import Task, TaskState
from numbergoup.palette import rarity_colour
from numbergoup.ui_qt.widgets.icons import dot_icon

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TaskMenuHost


def build_task_menu(host: TaskMenuHost, state: TaskState) -> QMenu:
    """Return the menu for ``state``'s task (the caller shows it)."""
    task = state.task
    tasks = host.book.tasks
    menu = QMenu(host.dialog_parent())

    def item(
        parent: QMenu, label: str, command: Callable[[], object], *, checked: bool | None = None
    ) -> QAction:
        action = QAction(label, parent)
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
        action.triggered.connect(lambda _checked=False: command())
        parent.addAction(action)
        return action

    if state.done_today:
        item(menu, "Undo today's completion", functools.partial(host.undo_task, task.id))
        menu.addSeparator()
    item(
        menu,
        "Unpin from Daily tasks" if task.starred else "Pin to Daily tasks",
        functools.partial(toggle_pin, host, task),
    )

    schedule = menu.addMenu("Schedule")
    for index, name in enumerate(WEEKDAY_NAMES):
        bit = 1 << index
        item(
            schedule,
            f"{name}  (weekly duty)",
            functools.partial(host.call, tasks.set_schedule, task.id, task.weekdays ^ bit),
            checked=bool(task.weekdays & bit),
        )
    schedule.addSeparator()
    item(
        schedule,
        "Every day",
        functools.partial(host.call, tasks.set_schedule, task.id, EVERY_DAY),
        checked=task.is_every_day,
    )
    item(
        schedule,
        "No schedule",
        functools.partial(host.call, tasks.set_schedule, task.id, 0),
        checked=not task.weekdays,
    )

    rarities = menu.addMenu("Rarity")
    for rarity in Rarity:
        action = item(
            rarities,
            f"{rarity.label}  (+{rarity.xp} XP)",
            functools.partial(host.call, tasks.set_rarity, task.id, rarity),
            checked=rarity is task.rarity,
        )
        action.setIcon(dot_icon(rarity_colour(rarity, host.colours)))

    stats = menu.addMenu("Stats")
    for skill in Skill:
        chosen = set(task.skills) ^ {skill}
        action = item(
            stats,
            f"{skill.label}  ({skill.blurb})",
            functools.partial(host.call, tasks.set_skills, task.id, chosen),
            checked=skill in task.skills,
        )
        action.setEnabled(bool(chosen))  # a task keeps at least one stat

    categories = menu.addMenu("Category")
    for category in Category:
        item(
            categories,
            category.label,
            functools.partial(host.call, tasks.set_category, task.id, category),
            checked=category is task.category,
        )

    item(menu, "Rename…", functools.partial(rename, host, task))
    menu.addSeparator()
    item(menu, "Delete from catalogue", functools.partial(delete, host, task))
    return menu


def toggle_pin(host: TaskMenuHost, task: Task) -> None:
    """Pin a task to Daily tasks, or unpin it."""
    if host.call(host.book.tasks.set_starred, task.id, not task.starred) is not None:
        host.say(
            f"Unpinned “{task.title}”."
            if task.starred
            else f"Pinned “{task.title}” to Daily tasks."
        )


def rename(host: TaskMenuHost, task: Task) -> None:
    """Ask for a new title."""
    title, ok = QInputDialog.getText(host.dialog_parent(), "Rename task", "Task:", text=task.title)
    if ok:
        host.call(host.book.tasks.rename, task.id, title)


def delete(host: TaskMenuHost, task: Task) -> None:
    """Remove a task from the catalogue after asking."""
    answer = QMessageBox.question(
        host.dialog_parent(),
        "Delete task",
        f"Remove “{task.title}” from the catalogue?\n\nXP you've already earned from it is kept.",
    )
    if answer == QMessageBox.StandardButton.Yes:
        host.call(host.book.tasks.delete, task.id)
