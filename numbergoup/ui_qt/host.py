"""What each Qt component may use from the main window (like ``ui.host`` for Tk).

Components take a small host interface instead of the whole
:class:`~numbergoup.ui_qt.app.MainWindow`; mypy checks the window provides it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from numbergoup.palette import Palette
    from numbergoup.service.book import Book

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


class CharacterHost(HasBook, Coloured, Feedback, Protocol):
    """What the character strip uses."""
