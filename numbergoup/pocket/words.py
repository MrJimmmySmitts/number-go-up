"""The pocket view's words: what the phone's Town Square and the mini window both say."""

from __future__ import annotations

from numbergoup.catalogue import CatalogueItem
from numbergoup.domain.progress import Outcome
from numbergoup.games.coin import coin_for
from numbergoup.pocket.board import MONTHLY, YEARLY
from numbergoup.pocket.today import Today, TodayTask
from numbergoup.sound.packs import won_at
from numbergoup.wording.coin import coin_text

ALL_DONE_DAILY = "Everything's done for today."
NO_DUTIES = "No weekly duties yet. Give a task its days on the computer."
ALL_DONE_DUTIES = "All caught up on this week's duties."
NO_MONTHLY = "No monthly tasks yet. Give a task its day of the month on the computer."
ALL_DONE_MONTHLY = "All caught up on this month's tasks."
NO_YEARLY = "No yearly tasks yet. Give a task its date on the computer."
ALL_DONE_YEARLY = "All caught up on this year's tasks."
NO_CHALLENGES = "No challenges left today. Deal a new set for more."
NEW_SET = "New set"
ALSO_DONE = "Also done today?"
ALSO_DONE_TIP = (
    "Everyday things you might have done as well, or could still do. Tick one off to "
    "earn its XP and coin; it joins your tasks (not your dailies)."
)
DID_IT = "Did it"
OTHER_IDEAS = "Other ideas"
OTHER_IDEAS_TIP = "Deal other suggestions for today"
NEW_SET_TIP = "Deal a new set of today's challenges"
ADD_TASK = "Add a task"
FIND_TASK = "Find in the list"
NOTHING_FOUND = "Nothing in the list has those words."
ADD_JOURNAL = "Add to today's journal"


def subtitle(item: TodayTask) -> str:
    """Return a task row's second line, such as ``Rare · +40 XP · 🪙 4 · STR · ▲ 3``."""
    parts = [item.rarity.label, f"+{item.reward} XP", coin_text(item.coin)]
    if item.skills:
        parts.append(" ".join(skill.short for skill in item.skills))
    if item.streak:
        parts.append(f"▲ {item.streak}")
    return "  ·  ".join(parts)


def summary_text(today: Today) -> str:
    """Return the line under the level bar."""
    parts = [f"{today.into:,} / {today.needed:,} XP"]
    if today.done_count or today.xp_today:
        parts.append(f"{today.done_count} done today, +{today.xp_today:,} XP")
    if today.streak:
        parts.append(f"▲ {today.streak}-day streak")
    return "  ·  ".join(parts)


def outcome_text(item: TodayTask, outcome: Outcome) -> str:
    """Return the message after completing a task, such as ``Run: +40 XP · +🪙 4``."""
    message = f"{item.title}: +{outcome.xp} XP"
    if outcome.coin:
        message += f"  ·  +{coin_text(outcome.coin)}"
        if outcome.critical:
            message += " (critical: double coin!)"
    if outcome.character_level_up:
        message += f"  ·  Level {outcome.character_level_up}!"
        pack = won_at(outcome.character_level_up)
        if pack:
            message += f"  ·  New sound pack: {pack.label}"
    if outcome.board_cleared:
        message += "  ·  Board cleared!"
    elif outcome.first_today:
        message += "  ·  First of the day"
    return message


def gain_lines(outcome: Outcome) -> tuple[str, ...]:
    """Return what rises off a task done on the phone: ``+40 XP · +🪙 4``, then any marks.

    The marks are a critical's double coin, a level reached, a cleared board or the day's
    first task, as :func:`outcome_text` says them, but short.
    """
    gain = f"+{outcome.xp} XP"
    if outcome.coin:
        gain += f"  ·  +{coin_text(outcome.coin)}"
    marks = []
    if outcome.critical and outcome.coin:
        marks.append("Critical!")
    if outcome.character_level_up:
        marks.append(f"Level {outcome.character_level_up}!")
    if outcome.board_cleared:
        marks.append("Board cleared!")
    elif outcome.first_today:
        marks.append("First of the day")
    return (gain, "  ·  ".join(marks)) if marks else (gain,)


def idea_line(item: CatalogueItem) -> str:
    """Return a suggestion's second line, such as ``Uncommon  ·  +25 XP  ·  🪙 3  ·  STR``."""
    stats = " ".join(skill.short for skill in item.skills)
    parts = [item.rarity.label, f"+{item.rarity.xp} XP", coin_text(coin_for(item.rarity)), stats]
    return "  ·  ".join(part for part in parts if part)


def empty_list(key: str, any_at_all: bool) -> str:
    """Return what list ``key`` (Weeklies, Monthlies or Yearlies) says with nothing to do.

    With none of its kind at all (``any_at_all`` false), it says how to add one.
    """
    if key == MONTHLY:
        return ALL_DONE_MONTHLY if any_at_all else NO_MONTHLY
    if key == YEARLY:
        return ALL_DONE_YEARLY if any_at_all else NO_YEARLY
    return ALL_DONE_DUTIES if any_at_all else NO_DUTIES
