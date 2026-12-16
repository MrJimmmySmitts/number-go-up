"""Item cards: what a tooltip says, laid out like an item's description in an RPG.

A card reads top to bottom: its **title** (in its rarity's or stat's colour, else the
highlight), a **kind** line saying what sort of thing it is, **details** in grey, the
**effects** it has in green (``+60 XP``), a **hint** on how to use it, and a line of
**flavour** in gold. Only the title is needed; a toolkit draws the rest it's given.

Only things whose meaning isn't already on screen get a card: what a figure means,
what a task is worth, a gesture that can't be seen (right-click, double-click, drag).
A button whose label says what it does gets none.

The builders here are shared by the desktop's panels and its mini window, so a task,
a stat or the character reads the same wherever it's hovered. No toolkit.
"""

from __future__ import annotations

from dataclasses import dataclass

from numbergoup.domain.categories import Category
from numbergoup.domain.progress import Progress, character_title, next_title
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.domain.streaks import next_tier
from numbergoup.domain.tasks import TaskState
from numbergoup.games.coin import coin_for, with_streak

Tone = Rarity | Skill | None
"""What colours a card's title: a rarity, a stat, or (``None``) the highlight."""


@dataclass(frozen=True)
class ItemCard:
    """A tooltip's content, as an RPG item's description."""

    title: str
    tone: Tone = None
    kind: str = ""
    details: tuple[str, ...] = ()
    effects: tuple[str, ...] = ()
    hint: str = ""
    flavour: str = ""


STAT_FLAVOUR = {
    Skill.STRENGTH: "Strong arms make light work.",
    Skill.DEXTERITY: "Deft hands mend what swords break.",
    Skill.CONSTITUTION: "Rest, water and a warm meal: the oldest potions.",
    Skill.INTELLIGENCE: "Every page read is a spell learned, every ledger a map.",
    Skill.WISDOM: "A quiet mind hears the road ahead.",
    Skill.CHARISMA: "No adventurer travels far alone.",
}
"""A line of flavour for each stat."""

CATEGORY_FLAVOUR = {
    Category.SELF_CARE: "Tend the adventurer, and the adventure follows.",
    Category.FITNESS: "Each step trains the legs for longer roads.",
    Category.HOUSEWORK: "Even heroes sweep the floor.",
    Category.COOKING: "A good stew has saved more quests than any sword.",
    Category.GARDEN: "What you plant today, you harvest later.",
    Category.PETS: "Loyal companions deserve full bowls.",
    Category.WORK: "The guild pays those who show up.",
    Category.BUSINESS: "Your own banner, your own rules.",
    Category.LEARNING: "Knowledge weighs nothing in the pack.",
    Category.CODING: "Runes typed carefully compile once.",
    Category.CREATIVE: "Make something the world didn't have yesterday.",
    Category.SOCIAL: "Every tavern friend is a future ally.",
    Category.MONEY: "Count the coin before the coin counts you.",
    Category.ADMIN: "Paperwork: the dragon nobody sings about.",
    Category.MINDFULNESS: "Breathe. The quest will wait a moment.",
    Category.HOBBIES: "Play is how the spirit sharpens its blade.",
    Category.COMMUNITY: "A village is built one kindness at a time.",
    Category.ADVENTURE: "Beyond the map's edge, something waits.",
    Category.MAINTENANCE: "Oil the hinges before they creak.",
    Category.OTHER: "Not every deed fits a ballad.",
}
"""A line of flavour for each task category."""


def _joined(names: list[str]) -> str:
    """Return ``A``, ``A and B`` or ``A, B and C``."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def streak_tier_text(state: TaskState) -> str:
    """Return the streak tier a task is on, and the next: "Streak bonus +10% · +20% at 7 days".

    The tier is what doing it today pays (or paid): its streak counting today.
    """
    days = state.streak if state.done_today else state.streak + 1
    now = f"Streak bonus +{state.bonus_percent}%" if state.bonus_percent else "No streak bonus yet"
    upcoming = next_tier(days)
    if upcoming is None:
        return f"{now} (the top tier)"
    least, percent = upcoming
    return f"{now} · +{percent}% at {least} days"


def task_card(state: TaskState) -> ItemCard:
    """Return a task's card: its rarity, what it trains, what it's worth and its streak."""
    task = state.task
    if task.is_duty:
        sort = "weekly duty"
    elif task.is_monthly:
        sort = "monthly task"
    elif task.is_yearly:
        sort = "yearly task"
    elif task.is_every_day:
        sort = "daily task"
    else:
        sort = "task"
    details: list[str] = []
    if task.skills:
        names = _joined([skill.label for skill in task.skills])
        shared = " (its XP is shared)" if len(task.skills) > 1 else ""
        details.append(f"Trains {names}{shared}")
    if task.is_scheduled:
        details.append(f"Due {task.schedule}")
    details.append(task.category.label)
    if state.streak or state.best_streak:
        details.append(f"Streak {state.streak} · best {state.best_streak}")
    details.append(streak_tier_text(state))
    bonus = f" ({state.bonus_percent}% streak bonus)" if state.bonus_percent else ""
    earned = " earned" if state.done_today else ""
    return ItemCard(
        title=task.title,
        tone=task.rarity,
        kind=f"{task.rarity.label} {sort}" + (" · Starred" if task.starred else ""),
        details=tuple(details),
        effects=(
            f"+{state.reward} XP{bonus}{earned}",
            f"+{with_streak(coin_for(task.rarity), state.bonus_percent)} coin{bonus}{earned}",
        ),
        hint=(
            "Done today. Right-click to undo it."
            if state.done_today
            else "Hold until the ring fills to finish it. Right-click for more."
        ),
        flavour=CATEGORY_FLAVOUR.get(task.category, ""),
    )


def level_card(character: Progress) -> ItemCard:
    """Return the character's level card: progress through the level, and the next rank."""
    left = character.needed - character.into
    details = [f"{character.into:,} / {character.needed:,} XP through this level"]
    rank = next_title(character.level)
    if rank is not None:
        details.append(f"Next rank: {rank[1]}, at level {rank[0]}")
    details.append(f"{character.total:,} XP earned in all")
    return ItemCard(
        title=f"Level {character.level} · {character_title(character.level)}",
        kind="Your character",
        details=tuple(details),
        effects=(f"{left:,} XP to level {character.level + 1}",),
        hint="Every task you finish adds XP; rarer tasks add more.",
        flavour="Every legend starts at level one.",
    )


def streak_card(current: int, best: int) -> ItemCard:
    """Return the streak's card: the days in a row with a task done, and the best."""
    return ItemCard(
        title=f"{current}-day streak" if current else "No streak yet",
        kind="Streak",
        details=("Days in a row with at least one task done", f"Best: {best} days"),
        hint="" if current else "Finish a task today to start one.",
        flavour="Keep the fire lit, night after night.",
    )


def stat_card(skill: Skill, progress: Progress) -> ItemCard:
    """Return a stat's card: its level, its progress, and what trains it."""
    level, into, needed = progress.level, progress.into, progress.needed
    return ItemCard(
        title=f"{skill.label} · level {level}",
        tone=skill,
        kind="Stat",
        details=(f"{into:,} / {needed:,} XP through this level", f"Trained by {skill.blurb}"),
        effects=(f"{needed - into:,} XP to level {level + 1}",),
        flavour=STAT_FLAVOUR[skill],
    )


def coin_card() -> ItemCard:
    """Return the coin's card."""
    return ItemCard(
        title="Coin",
        kind="Currency",
        details=("Every task you finish earns coin; rarer tasks earn more",),
        hint="Spend it on cosmetics and prize boxes in Side Quests.",
        flavour="It jingles. That's half the fun.",
    )
