"""What the main window does for a task: press and hold, its menu, undo, and new tasks.

:class:`TaskActions` is the part of the main window the task cards, boards and
menus use. Holding is :class:`~numbergoup.ui_qt.hold.HoldController`'s job,
what a completion earns is
:func:`~numbergoup.ui_qt.main_window.completion.complete_held`'s, and the menu
is :func:`~numbergoup.ui_qt.task_menu.build_task_menu`'s.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from PySide6.QtCore import QPoint, Qt

from numbergoup.ui_qt.main_window.completion import complete_held
from numbergoup.ui_qt.task_menu import build_task_menu
from numbergoup.ui_qt.windows.new_task_dialog import NewTaskDialog

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget
    from sketchkit.palette import Palette

    from numbergoup.domain.categories import Category
    from numbergoup.domain.tasks import TaskState
    from numbergoup.service.book import Book
    from numbergoup.sound import SoundPlayer
    from numbergoup.ui_qt.hold import HoldController, HoldTarget

T = TypeVar("T")


class TaskActions:
    """The main window's actions on tasks (a mixin for it)."""

    sounds: SoundPlayer
    _holds: HoldController

    if TYPE_CHECKING:  # what it uses from the rest of the window

        @property
        def book(self) -> Book:
            """The open profile's services (the window itself)."""
            raise NotImplementedError

        @property
        def colours(self) -> Palette:
            """The current palette (the window itself)."""
            raise NotImplementedError

        def dialog_parent(self) -> QWidget:
            """The window dialogs sit over (the window itself)."""
            raise NotImplementedError

        def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
            """Show ``message`` in the status line (the window itself)."""

        def refresh(self, *, animate: bool = True) -> None:
            """Redraw what depends on tasks and XP (``Refreshing``)."""

        def call(self, operation: Callable[..., T], *args: Any) -> T | None:
            """Run a data operation, reporting problems (the window itself)."""

        def centralWidget(self) -> QWidget:  # noqa: N802 - Qt's name
            """The window's page (Qt)."""
            raise NotImplementedError

    # ----- press and hold to complete -----

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging a task; it completes if held until the ring is full."""
        self._holds.begin(target)

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Cancel the charge if the task was let go of too soon."""
        self._holds.end(target, quiet=quiet)

    def _complete(self, target: HoldTarget) -> None:
        """Log the held task and show what it earned."""
        page = self.centralWidget()
        if page is not None:
            complete_held(self, page, target)

    # ----- the menu, undo and new tasks -----

    def task_menu(self, position: QPoint, state: TaskState) -> None:
        """Show the right-click menu for a task at the screen point ``position``."""
        build_task_menu(self, state).exec(position)

    def undo_task(self, task_id: int) -> None:
        """Take back today's completion of a task (and its XP); it returns to its list."""
        if self.call(self.book.tasks.undo_log, task_id) is not None:
            self.sounds.play("undo")
            self.say("Undone; its XP was taken back.")

    def new_task(self, title: str = "", category: Category | None = None) -> NewTaskDialog:
        """Open the dialog for adding your own task, pre-filled if given."""
        dialog = NewTaskDialog(self, title, category)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()  # window-modal, without blocking
        return dialog
