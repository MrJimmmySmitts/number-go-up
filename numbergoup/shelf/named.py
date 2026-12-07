"""What a game's spec takes from its cabinet: its key, name, icon and clock."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

from numbergoup.wording.taproom import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.games.cabinets import Cabinet


class Named(TypedDict):
    """The start of a :class:`~arcadeshell.spec.GameSpec`, as keywords."""

    key: str
    name: str
    icon: str
    timed: bool


def named(cabinet: Cabinet) -> Named:
    """Return ``cabinet``'s key, name, icon and whether it's against the clock."""
    icon = GAME_ICONS[cabinet]
    return Named(key=cabinet.key, name=cabinet.label, icon=icon, timed=cabinet.timed)
