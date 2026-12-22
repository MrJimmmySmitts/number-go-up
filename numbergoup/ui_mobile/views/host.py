"""What the phone's screens may use from the app (see ``views.app``)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol

from numbergoup.motion import Motion

if TYPE_CHECKING:
    import flet as ft
    from sketchkit.palette import Palette

    from numbergoup.games.cabinets import Cabinet
    from numbergoup.sound import SoundPlayer
    from numbergoup.ui_mobile.companion import Companion


class Tab(Protocol):
    """A tab of the open profile's screens: its control, and how to redraw it."""

    @property
    def control(self) -> ft.Control:
        """What the tab shows."""
        ...

    def refresh(self) -> None:
        """Redraw it from the open profile."""


class ScreenHost(Protocol):
    """The app, as a screen sees it."""

    @property
    def page(self) -> ft.Page:
        """The Flet page."""
        ...

    @property
    def companion(self) -> Companion:
        """The phone's profiles and the open one."""
        ...

    @property
    def colours(self) -> Palette:
        """The palette matching the phone's light or dark mode."""
        ...

    @property
    def sounds(self) -> SoundPlayer:
        """The sound effects, as on the desktop (on or off as the open profile says)."""
        ...

    def toast(self, message: str, *, error: bool = False) -> None:
        """Show a short message at the bottom of the screen."""

    def attempt(self, work: Callable[[], Any]) -> bool:
        """Run ``work`` now, showing any problem; return whether it worked."""
        ...

    def in_background(
        self,
        work: Callable[[], Any],
        done: Callable[[Any], None],
        failed: Callable[[], None] = lambda: None,
    ) -> None:
        """Run slow ``work`` off the UI thread, then ``done`` with its result (or ``failed``)."""

    def go(self, place: str) -> None:
        """Show the screen at ``place`` (a key in :mod:`~numbergoup.ui_mobile.views.places`)."""

    def show_login(self, message: str = "", profile_id: str = "") -> None:
        """Go to the profile picker, with ``profile_id`` (if given) chosen."""

    def show_link(self) -> None:
        """Go to pairing with a computer."""

    def show_create(self) -> None:
        """Go to making a profile on this phone."""

    def show_give(self) -> None:
        """Go to adding the open profile to a computer."""

    def show_theme(self) -> None:
        """Show the Theme screen (the theme and Animations on this phone)."""
        ...

    @property
    def motion(self) -> Motion:
        """How much this phone animates now."""
        ...

    def show_licence(self) -> None:
        """Go to the Full version screen (a licence key is pasted there)."""

    def show_main(self, tab: int = 0) -> None:
        """Go to the open profile's screens, on tab ``tab`` (from 0, the Town Square)."""

    def show_game(self, cabinet: Cabinet, *, tour: bool = False) -> None:
        """Open ``cabinet``'s game, full screen (Side Quests' Play)."""

    def show_coin(self) -> None:
        """Show the coin there is to spend in the top bar (a task was done or undone)."""
