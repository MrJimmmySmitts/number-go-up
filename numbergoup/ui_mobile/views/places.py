"""Where everything is on the phone: the bottom bar's five tabs and the screens in each.

Eight screens are too many for a bottom bar (Material 3 keeps it to five), so related
ones share a tab, with a switch at its top: **Write** (the Journal and Notes), **Plan**
(the Calendar and the Quest Board) and **Play** (Side Quests and Records). The Town
Square and the Coffers have a tab each. A screen is found by its *place*, a key, so the
Town Square's widgets and the way back from a game go straight to it.
"""

from __future__ import annotations

from dataclasses import dataclass

import flet as ft

from numbergoup.licensing import Feature

SQUARE, JOURNAL, NOTES, CALENDAR, QUEST_BOARD, COFFERS, GAMES, RECORDS = (
    "square",
    "journal",
    "notes",
    "calendar",
    "quest_board",
    "coffers",
    "games",
    "records",
)
"""Each screen's place."""

NAMES = {
    SQUARE: "Town Square",
    JOURNAL: "Journal",
    NOTES: "Notes",
    CALENDAR: "Calendar",
    QUEST_BOARD: "Quest Board",
    COFFERS: "Coffers",
    GAMES: "Side Quests",
    RECORDS: "Records",
}
"""Each screen's name, on its tab's switch."""

FULL_VERSION = {
    CALENDAR: Feature.CALENDAR,
    COFFERS: Feature.COFFERS,
    QUEST_BOARD: Feature.QUEST_BOARD,
    GAMES: Feature.GAMES,
}
"""The screens the full version unlocks: view only until it's unlocked."""


@dataclass(frozen=True)
class TabSpec:
    """A tab of the bottom bar: its icons, its one-word label, its tooltip and its screens."""

    icon: ft.IconData
    selected_icon: ft.IconData
    label: str
    tip: str
    places: tuple[str, ...]


TABS = (
    TabSpec(
        ft.Icons.HOLIDAY_VILLAGE_OUTLINED, ft.Icons.HOLIDAY_VILLAGE, "Square",
        "Town Square: today at a glance", (SQUARE,),
    ),
    TabSpec(
        ft.Icons.EDIT_NOTE_OUTLINED, ft.Icons.EDIT_NOTE, "Write",
        "The Journal and Notes", (JOURNAL, NOTES),
    ),
    TabSpec(
        ft.Icons.CALENDAR_MONTH_OUTLINED, ft.Icons.CALENDAR_MONTH, "Plan",
        "The Calendar and the Quest Board", (CALENDAR, QUEST_BOARD),
    ),
    TabSpec(
        ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS, "Coffers",
        "Coffers: goals and money", (COFFERS,),
    ),
    TabSpec(
        ft.Icons.SPORTS_ESPORTS_OUTLINED, ft.Icons.SPORTS_ESPORTS, "Play",
        "Side Quests and Records", (GAMES, RECORDS),
    ),
)  # fmt: skip
"""The bottom bar, in order.

One short word each, so every label fits one line and the icons line up; the tooltip
names what's inside. The icons are outlined, and filled when their tab is chosen, as
Material 3 does.
"""


def where(place: str) -> tuple[int, int]:
    """Return the tab ``place`` is in and its index there; anything else is the Town Square."""
    for tab, spec in enumerate(TABS):
        if place in spec.places:
            return tab, spec.places.index(place)
    return 0, 0
