"""What each UI component may use from the window that hosts it.

Components don't take the whole :class:`~numbergoup.ui.app.App`. Each takes a
small host interface listing just what it needs, built from the capabilities
below. ``App`` provides all of them (mypy checks this wherever it hands itself
to a component), so ``App`` can change freely as long as it keeps these
promises, and a component can be reused with any other host that does.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

if TYPE_CHECKING:
    import tkinter as tk

    from numbergoup.domain.rarity import Rarity
    from numbergoup.domain.tasks import TaskState
    from numbergoup.service.book import Book
    from numbergoup.ui.hold import HoldTarget
    from numbergoup.palette import Palette
    from numbergoup.ui.theme import Fonts, Theme

T = TypeVar("T")


# ----- capabilities -----


class Themed(Protocol):
    """The window and how to draw in it."""

    @property
    def root(self) -> tk.Tk:
        """The main window."""
        ...

    @property
    def theme(self) -> Theme:
        """The palette, fonts and screen scale."""
        ...

    @property
    def palette(self) -> Palette:
        """The current colours."""
        ...

    @property
    def fonts(self) -> Fonts:
        """The fonts."""
        ...


class HasBook(Protocol):
    """The open profile's services."""

    @property
    def book(self) -> Book:
        """The open profile's services."""
        ...


class Feedback(Protocol):
    """Telling the user how things went."""

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status bar for a few seconds."""

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems; ``None`` if it failed."""


class Menus(Protocol):
    """Pop-up menus in the current theme."""

    def menu(self) -> tk.Menu:
        """Return an empty pop-up menu."""
        ...

    def popup(self, menu: tk.Menu, x: int, y: int) -> None:
        """Show ``menu`` at the screen point ``(x, y)``."""

    def popup_below(self, menu: tk.Menu, widget: tk.Misc) -> None:
        """Show ``menu`` just under ``widget``."""

    def rarity_items(
        self, menu: tk.Menu, current: Rarity | None, choose: Callable[[Rarity], object]
    ) -> None:
        """Add one coloured entry per rarity to ``menu``."""


class TaskMenus(Protocol):
    """The right-click menu for a task."""

    def task_menu(self, event: tk.Event[Any], state: TaskState) -> None:
        """Show the menu for ``state``'s task."""


class Holds(Protocol):
    """Press-and-hold to complete a task."""

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging ``target``."""

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Let go of ``target``: cancel the charge if it was too soon."""

    def cancel_hold(self, target: HoldTarget) -> bool:
        """Stop charging ``target`` (a press that turned into a drag)."""
        ...


# ----- hosts, one per kind of component -----


class CharacterHost(Themed, HasBook, Feedback, Protocol):
    """What the character strip uses."""


class EditorHost(Themed, HasBook, Feedback, Menus, Protocol):
    """What the journal and notes editors use."""


class DialogHost(Themed, HasBook, Feedback, Menus, Protocol):
    """What the new-task dialog uses."""


class RecordsHost(Themed, HasBook, Protocol):
    """What the records window uses (it lists today's completions, with undo)."""

    def close_records(self) -> None:
        """Close the records window."""

    def undo_task(self, task_id: int) -> None:
        """Take back today's completion of a task."""


class CardHost(Themed, Feedback, TaskMenus, Holds, Protocol):
    """What a task card uses."""


class BoardHost(CardHost, DialogHost, Protocol):
    """What a gallery board uses (it makes cards and opens the new-task dialog)."""


class ChallengeHost(CardHost, HasBook, Protocol):
    """What the challenges strip uses (it makes cards)."""


class MiniHost(Themed, HasBook, Feedback, Holds, Protocol):
    """What the mini window uses."""

    def close_mini(self) -> None:
        """Close the mini window and bring back the full one."""
