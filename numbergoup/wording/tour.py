"""The spotlight tour's stops: what each part of the Town Square is for.

The tour runs once on a new profile, when its routine survey ends (finished or
skipped), and again whenever it's asked for from Settings, Take the tour. It stops
at each panel the layout places and at the title bar's coin and buttons, in the
order here; a panel that's been taken away is passed over.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from numbergoup.square.layout import PanelKind

COIN = "coin"
RECORDS = "records"
UNLOCK = "unlock"
SETTINGS = "settings"
MINI = "mini"
BAR_STOPS = frozenset({COIN, RECORDS, UNLOCK, SETTINGS, MINI})
"""The stops on the title bar, always made (the rest are panels, by their keys)."""


@dataclass(frozen=True)
class Stop:
    """One stop: what it lights (a bar stop's name, or a panel's key), its title and words."""

    key: str
    title: str
    text: str


STOPS: tuple[Stop, ...] = (
    Stop(
        PanelKind.BOARD.key,
        "The Bounty Board",
        "Your tasks: the dailies, weeklies, monthlies and yearlies. Press and hold a card to"
        " complete it, type in the box to add one, and right-click a card to schedule it.",
    ),
    Stop(
        PanelKind.STATS.key,
        "Your character",
        "Every task done earns XP for its stats, from Strength to Charisma. Stats level up,"
        " and so does your character.",
    ),
    Stop(
        COIN,
        "Coin",
        "Every task you finish earns coin, and rarer tasks earn more. Spend it on cosmetics"
        " and prize boxes in Side Quests.",
    ),
    Stop(
        PanelKind.QUESTS.key,
        "Side Quests",
        "Games for a break between tasks. Your level comes with you, and each game keeps"
        " its records.",
    ),
    Stop(
        PanelKind.JOURNAL.key,
        "The Journal",
        "A few bullets about your day. Keep it up day after day for a streak, as with tasks.",
    ),
    Stop(
        PanelKind.NOTES.key,
        "Notes",
        "Lists, ideas, anything worth keeping: write it down here.",
    ),
    Stop(
        PanelKind.CALENDAR.key,
        "The Calendar",
        "What's coming up in the next two weeks. Full calendar opens the whole month, with"
        " each day's events, notes and what was done.",
    ),
    Stop(
        PanelKind.BUDGET.key,
        "The Coffers",
        "Growing your money: set goals, put money towards them, and see each month come in"
        " and go out.",
    ),
    Stop(
        PanelKind.QUEST_BOARD.key,
        "The Quest Board",
        "For big jobs that take weeks, step by step. The Main Quest's next step shows on the"
        " Bounty Board.",
    ),
    Stop(
        RECORDS,
        "Records",
        "Every record in one place: streaks, bests, totals and charts, and the secrets"
        " you've found.",
    ),
    Stop(
        UNLOCK,
        "Unlock Mode",
        "Move, resize, add and take away panels, then lock the layout when it's how you like it.",
    ),
    Stop(
        SETTINGS,
        "Settings",
        "Sound, music, the theme, animations, linking a phone and more. Take the tour is"
        " here too, to see this again.",
    ),
    Stop(
        MINI,
        "Mini view",
        "A small window of your tasks, notes and journal, to keep beside your work.",
    ),
)
"""Every stop, in the tour's order."""


def stops_for(placed: Iterable[str]) -> tuple[Stop, ...]:
    """Return the stops to make: the bar's, and the panels ``placed`` (by their keys)."""
    keys = set(placed) | BAR_STOPS
    return tuple(stop for stop in STOPS if stop.key in keys)


def step_text(index: int, count: int) -> str:
    """Return where the tour is: "3 of 13" for the stop at ``index`` (from 0) of ``count``."""
    return f"{index + 1} of {count}"
