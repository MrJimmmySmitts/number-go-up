"""The Greenhouse on the phone: the Greenhouse's own screen, over the companion.

The screen (stands, words and the Supplies bench) is the Greenhouse's,
:class:`greenhouse.phone.screen.GreenhouseScreen`; :class:`ShedHost` gives it
what it needs from the app: the Greenhouse from the profile's ledger, the
character's level as the gardener's, tending it as a change that syncs, and the
app's own toasts.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

import flet as ft
from greenhouse.greenhouse import Act, Greenhouse
from greenhouse.phone.screen import GreenhouseScreen
from greenhouse.words import TAP_CONTROLS
from sketchkit.palette import Palette

from numbergoup.games.cabinets import Cabinet
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.taproom import GAME_ICONS

T = TypeVar("T")
GARDENER = "Your character's level is the gardener's: levels open more stands and new seeds."
"""How the gardener grows in the app (its own help line, in place of the Greenhouse's)."""


class ShedHost:
    """The Greenhouse's host on the phone: the companion's Greenhouse and the app's toasts."""

    def __init__(self, host: ScreenHost) -> None:
        """Serve the screen from ``host``'s companion."""
        self._host = host

    @property
    def page(self) -> ft.Page:
        """The Flet page."""
        return self._host.page

    @property
    def colours(self) -> Palette:
        """The app's colours."""
        return self._host.colours

    def extras(self) -> list[ft.Control]:
        """Return nothing more for beside the title (the character's level is elsewhere)."""
        return []

    def _ask(self, work: Callable[[], T]) -> T | None:
        found: list[T] = []
        if self._host.attempt(lambda: found.append(work())):
            return found[0]
        return None

    def state(self) -> Greenhouse | None:
        """Return the Greenhouse as it is now (``None`` if it couldn't be read: that's said)."""
        return self._ask(self._host.companion.shed)

    def level(self) -> int:
        """Return the gardener's level: the character's (1 if it couldn't be read)."""
        return self._ask(self._host.companion.gardener) or 1

    def tend(self, act: Act) -> bool:
        """Do ``act`` as a change; return whether it was done (a refusal is said)."""
        return self._host.attempt(lambda: self._host.companion.tend(act))

    def say(self, message: str) -> None:
        """Show ``message`` as a toast."""
        self._host.toast(message)


def shed_screen(host: ScreenHost) -> GreenhouseScreen:
    """Return the Greenhouse's screen for the app on the phone."""
    cabinet = Cabinet.SHED
    title = f"{GAME_ICONS[cabinet]} {cabinet.label}"
    return GreenhouseScreen(ShedHost(host), title, (*TAP_CONTROLS, GARDENER))
