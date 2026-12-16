"""Moments: how something done is shown, what's said, and how many coins burst (no toolkit).

Both UIs ask :func:`moment_of` what a finished task, quest step or journal entry
earned should look like, so the computer and the phone agree:

* :attr:`Showing.INLINE`: on the thing itself (the XP and coin chips, a few coins
  bursting out), with no pop-up. A quest step, an everyday task.
* :attr:`Showing.BRIEF`: a pop-up that goes by itself. A milestone reached, every
  daily done, a new record, a streak begun or reaching a mark, a total going up past
  one, a level-up, a critical, Epic or Legendary loot. A streak of 30 days (12 weeks)
  or a total of 1,000 or more brings a shower of coins.
* :attr:`Showing.LASTING`: a pop-up that stays until it's dismissed. A whole quest
  finished, a streak of a year (52 weeks), a total of 100,000.

The biggest of them wins, and every heading it earned is kept, in a fixed order.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum

from numbergoup.domain.milestones import Size
from numbergoup.domain.progress import Outcome, character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.sound.packs import won_text
from numbergoup.wording.coin import coin_text

RARE_LOOT = (Rarity.EPIC, Rarity.LEGENDARY)
"""The rarities whose loot is announced with a pop-up."""


class Showing(Enum):
    """How a moment is shown, from the least to the most."""

    INLINE = "inline"
    BRIEF = "brief"
    LASTING = "lasting"


class Coins(IntEnum):
    """How many coins burst out of the thing done."""

    NONE = 0
    FEW = 6
    MANY = 12
    SHOWER = 24


@dataclass(frozen=True)
class Moment:
    """How one thing done is shown: a pop-up or not, its words and its coins."""

    showing: Showing
    headings: tuple[str, ...]
    lines: tuple[str, ...]
    coins: Coins

    @property
    def heading(self) -> str:
        """Return the headings as one line, such as ``BOARD CLEARED  ·  CRITICAL``."""
        return "  ·  ".join(self.headings)


def _words(outcome: Outcome) -> tuple[list[str], list[str]]:
    """Return the headings and lines announcing ``outcome`` (empty for nothing big)."""
    headings: list[str] = []
    lines: list[str] = []
    if outcome.character_level_up:
        level = outcome.character_level_up
        headings.append("LEVEL UP")
        lines.append(f"You are now level {level}  ·  {character_title(level)}")
        if won_text(level):
            lines.append(won_text(level))
    if outcome.new_records:
        headings.append("NEW RECORD")
        lines += outcome.new_records
    streaks = [m.text for m in outcome.milestones if m.streak]
    if streaks:
        headings.append("STREAK")
        lines += streaks
    totals = [m.text for m in outcome.milestones if not m.streak]
    if totals:
        headings.append("NUMBER GO UP")
        lines += totals
    if outcome.board_cleared:
        headings.append("BOARD CLEARED")
        lines.append("Every task on the board is done. The tavern raises a mug.")
    if outcome.quest_milestone == "quest":
        headings.append("QUEST COMPLETE")
        lines.append(f"{outcome.milestone_name}: a trophy for the hall")
        if outcome.prize_box:
            lines.append(f"A prize box for {outcome.prize_box} waits in Side Quests")
    elif outcome.quest_milestone == "stage":
        headings.append("MILESTONE REACHED")
        lines.append(outcome.milestone_name or "Every step done")
    if outcome.critical:
        headings.append("CRITICAL")
        lines.append(f"Double coin: {coin_text(outcome.coin)}")
    if outcome.rarity in RARE_LOOT and outcome.task is not None:  # the loot leads
        headings.insert(0, outcome.rarity.label.upper())
        lines.insert(0, outcome.task.title)
    if outcome.secrets:  # and a secret leads everything
        headings.insert(0, "SECRET FOUND")
        lines[:0] = outcome.secrets
    return headings, lines


def _coins(outcome: Outcome) -> Coins:
    biggest = max((m.size for m in outcome.milestones), default=None)
    if (
        outcome.quest_milestone == "quest"
        or outcome.board_cleared
        or outcome.secrets
        or (biggest or 0) >= Size.BIG
    ):
        return Coins.SHOWER
    big = (
        biggest is not None
        or outcome.character_level_up
        or outcome.quest_milestone == "stage"
        or outcome.critical
        or outcome.rarity in RARE_LOOT
    )
    if big:
        return Coins.MANY
    return Coins.FEW if outcome.xp or outcome.coin else Coins.NONE


def moment_of(outcome: Outcome) -> Moment:
    """Return how what ``outcome`` earned is shown."""
    headings, lines = _words(outcome)
    huge = any(m.size is Size.HUGE for m in outcome.milestones)
    if outcome.quest_milestone == "quest" or outcome.secrets or huge:
        showing = Showing.LASTING
    elif lines:
        showing = Showing.BRIEF
    else:
        showing = Showing.INLINE
    return Moment(showing, tuple(headings), tuple(lines), _coins(outcome))
