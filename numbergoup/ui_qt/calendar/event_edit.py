"""Changing an event from wherever it shows (Qt): its window, and its right-click menu.

Coming up, the month's cells and the picked day all open an event the same way:
a click opens :class:`~numbergoup.ui_qt.calendar.event_dialog.EventDialog` on it,
and a right-click offers the same, then a quick delete.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QWidget

from numbergoup.domain.events import Event
from numbergoup.ui_qt.calendar.event_dialog import EventDialog

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarHost

EDIT = "Change or delete…"
DELETE = "Delete"
EVENT_HINT = "Click to change or delete it; right-click for more."

Action = tuple[str, Callable[[], object]]
"""A menu entry: its label, and what choosing it runs."""


def open_event(host: CalendarHost, event: Event) -> None:
    """Open ``event`` in its window, to change or delete it."""
    EventDialog(host, event.day, event).exec()


def delete_event(host: CalendarHost, event: Event) -> None:
    """Take ``event`` off the calendar at once, and say so."""
    if host.call(host.book.calendar.delete_event, event.id) is not None:
        host.say(f"Deleted “{event.title}”.")


def event_actions(host: CalendarHost, event: Event, more: Sequence[Action] = ()) -> list[Action]:
    """Return an event's menu: open it, then ``more`` (if any), then delete it."""
    return [
        (EDIT, lambda: open_event(host, event)),
        *more,
        (DELETE, lambda: delete_event(host, event)),
    ]


def show_menu(parent: QWidget, point: QPoint, actions: Sequence[Action]) -> None:
    """Pop up ``actions`` as a menu at ``point`` (on the screen)."""
    menu = QMenu(parent)
    for label, command in actions:
        action = QAction(label, menu)
        action.triggered.connect(lambda _checked=False, run=command: run())
        menu.addAction(action)
    menu.exec(point)
