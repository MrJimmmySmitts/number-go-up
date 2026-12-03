"""What each component may use from the main window.

Components take a small host interface instead of the whole
:class:`~numbergoup.ui_qt.app.MainWindow`; mypy checks the window provides it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

if TYPE_CHECKING:
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QWidget

    from numbergoup.domain.categories import Category
    from numbergoup.domain.tasks import TaskState
    from numbergoup.palette import Palette
    from numbergoup.service.book import Book
    from numbergoup.sound import SoundPlayer
    from numbergoup.ui_qt.hold import HoldTarget
    from numbergoup.ui_qt.phone_link import PhoneLink

T = TypeVar("T")


class HasBook(Protocol):
    """The open profile's services."""

    @property
    def book(self) -> Book:
        """The open profile's services."""
        ...


class Coloured(Protocol):
    """The current colours, and a window to parent dialogs on."""

    @property
    def colours(self) -> Palette:
        """The current palette."""
        ...

    def dialog_parent(self) -> QWidget:
        """The window dialogs should sit over."""
        ...


class Feedback(Protocol):
    """Telling the user how things went."""

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status line for a few seconds."""

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems; ``None`` if it failed."""


class TaskMenus(Protocol):
    """The right-click menu for a task."""

    def task_menu(self, position: QPoint, state: TaskState) -> None:
        """Show the menu for ``state``'s task at the screen point ``position``."""


class Holds(Protocol):
    """Press-and-hold to complete a task."""

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging ``target``."""

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Let go of ``target``: cancel the charge if it was too soon."""


class NewTasks(Protocol):
    """Adding your own task."""

    def new_task(self, title: str = "", category: Category | None = None) -> object:
        """Start adding a task, optionally pre-filled (returns the dialog)."""


class Undo(Protocol):
    """Taking back today's completion of a task."""

    def undo_task(self, task_id: int) -> None:
        """Take back today's completion of a task (and its XP)."""


class TaskMenuHost(HasBook, Coloured, Feedback, Undo, Protocol):
    """What the task menu uses."""


class EditorHost(HasBook, Coloured, Feedback, Protocol):
    """What the journal and notes panels use."""


class DialogHost(HasBook, Coloured, Feedback, Protocol):
    """What the new-task dialog uses."""


class RecordsHost(HasBook, Coloured, Undo, Protocol):
    """What the records window uses (it lists today's completions, with undo)."""

    def close_records(self) -> None:
        """The records window has closed."""


class LinkHost(HasBook, Coloured, Feedback, Protocol):
    """What the "Link a phone" window uses."""

    @property
    def phone_link(self) -> PhoneLink:
        """The open profile's link to its phones."""
        ...

    def close_link(self) -> None:
        """The "Link a phone" window has closed."""


class MiniHost(HasBook, Coloured, Feedback, Holds, Protocol):
    """What the mini window and its rows use."""

    def close_mini(self) -> None:
        """Close the mini window and bring back the full one."""


class CharacterHost(HasBook, Coloured, Feedback, Protocol):
    """What the character strip uses."""


class CardHost(Coloured, Feedback, TaskMenus, Holds, Protocol):
    """What a task card uses."""


class BoardHost(CardHost, HasBook, NewTasks, Protocol):
    """What a gallery board uses (it makes cards and can start a new task)."""


class ChallengeHost(CardHost, HasBook, Protocol):
    """What the challenges strip uses (it makes cards)."""


class SettingsHost(HasBook, Coloured, Feedback, Protocol):
    """What the Settings menu uses (sound, volume, theme, phones)."""

    @property
    def sounds(self) -> SoundPlayer:
        """The sound effects player."""
        ...

    @property
    def can_link(self) -> bool:
        """Whether this profile can be linked to a phone."""
        ...

    def toggle_theme(self) -> None:
        """Switch between light and dark."""

    def open_link(self) -> None:
        """Show the "Link a phone" window."""


class TitleHost(SettingsHost, Protocol):
    """What the Tavern's title bar uses."""

    @property
    def unlocked(self) -> bool:
        """Whether Unlock Mode is on (panels can be moved and resized)."""
        ...

    def set_unlocked(self, on: bool) -> None:
        """Turn Unlock Mode on or off (off saves the layout)."""

    def reset_layout(self) -> None:
        """Put the panels back where a new profile has them."""

    def open_records(self) -> None:
        """Show the Records window."""

    def open_mini(self) -> None:
        """Swap to the small always-on-top window."""


class TaproomHost(HasBook, Coloured, Feedback, Protocol):
    """What the Taproom's panel and page use."""

    def open_taproom(self) -> None:
        """Show the full Taproom page in place of the Tavern's panels."""

    def close_taproom(self) -> None:
        """Go back from the Taproom page to the Tavern's panels."""

    def open_garden(self) -> None:
        """Show the Garden's page."""

    def open_forge(self) -> None:
        """Show the Forge's page."""

    def open_library(self) -> None:
        """Show the Library's page."""

    def open_observatory(self) -> None:
        """Show the Observatory's page."""

    def open_adventurers(self) -> None:
        """Show the Adventurers' board's page."""

    def open_hearth(self) -> None:
        """Show the hearth fire's page."""


class GardenHost(HasBook, Coloured, Feedback, Protocol):
    """What the Garden's page uses."""

    def close_garden(self) -> None:
        """Go back from the Garden to the Taproom."""


class ForgeHost(HasBook, Coloured, Feedback, Protocol):
    """What the Forge's page uses."""

    def close_forge(self) -> None:
        """Go back from the Forge to the Taproom."""


class LibraryHost(HasBook, Coloured, Feedback, Protocol):
    """What the Library's page uses."""

    def close_library(self) -> None:
        """Go back from the Library to the Taproom."""


class ObservatoryHost(HasBook, Coloured, Feedback, Protocol):
    """What the Observatory's page uses."""

    def close_observatory(self) -> None:
        """Go back from the Observatory to the Taproom."""


class AdventurersHost(HasBook, Coloured, Feedback, Protocol):
    """What the Adventurers' board's page uses."""

    def close_adventurers(self) -> None:
        """Go back from the Adventurers' board to the Taproom."""


class HearthHost(HasBook, Coloured, Feedback, Protocol):
    """What the hearth fire's page uses."""

    def close_hearth(self) -> None:
        """Go back from the hearth fire to the Taproom."""
