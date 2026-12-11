"""The six stats tasks train, guessing them from a title, and sharing out XP.

Each stat covers one area of daily life, and every task trains one or more. A
completion's XP is shared evenly between its task's stats (:func:`split_xp`), so the
stats always add up to the XP earned from tasks. Each stat levels up on its own;
the games don't use them yet.

They are D&D's six attributes. For a while they had other names (Might, Hearth and so
on), but the values stored were always these, so older profiles keep working.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from enum import Enum


class Skill(str, Enum):
    """The six stats that tasks train, in D&D's order. Each value is the key stored for it."""

    STRENGTH = "strength"
    DEXTERITY = "dexterity"
    CONSTITUTION = "constitution"
    INTELLIGENCE = "intelligence"
    WISDOM = "wisdom"
    CHARISMA = "charisma"

    @property
    def label(self) -> str:
        """Return the full name, such as ``Strength``."""
        return self.name.capitalize()

    @property
    def short(self) -> str:
        """Return the three-letter tag, such as ``STR``."""
        return self.name[:3]

    @property
    def blurb(self) -> str:
        """Return what kind of task trains this stat."""
        return _SKILL_BLURBS[self]


DEFAULT_SKILL = Skill.DEXTERITY
"""The stat a task gets when nothing in its title suggests one."""

_SKILL_BLURBS = {
    Skill.STRENGTH: "exercise, movement and sport",
    Skill.DEXTERITY: "chores, cooking, repairs, the garden and pets",
    Skill.CONSTITUTION: "sleep, food, water, medication and hygiene",
    Skill.INTELLIGENCE: "work, study, reading, admin and money",
    Skill.WISDOM: "rest, mindfulness, journaling and hobbies",
    Skill.CHARISMA: "friends, family, calls and kindness",
}


_SKILL_KEYWORDS = {
    Skill.STRENGTH: (
        "walk run jog gym park swim bike cycl ride lift workout exercise hike stretch "
        "push squat steps train sport marathon climb surf kayak paddle"
    ),
    Skill.DEXTERITY: (
        "cook bake clean tidy fix repair build wash laundry dish mow vacuum garden "
        "declutter organis organiz shop grocer errand"
    ),
    Skill.CONSTITUTION: (
        "sleep water drink eat meal veg fruit doctor dentist medic vitamin bed health "
        "breakfast lunch dinner screen shower bath teeth floss skincare pill nap"
    ),
    Skill.INTELLIGENCE: (
        "code coding program python java learn study read book course research write project "
        "debug docs portfolio tutorial ship certif report essay work plan budget invoice tax "
        "admin financ bill schedule pay"
    ),
    Skill.WISDOM: (
        "journal reflect meditat rest relax yoga breath paint draw photo craft sew guitar "
        "piano music bird hobby nature gratitude grateful therapy"
    ),
    Skill.CHARISMA: (
        "call friend family mum dad meet network client email messag social party chat visit "
        "linkedin apply interview pitch catch host kind gift"
    ),
}


def suggest_skills(title: str) -> tuple[Skill, ...]:
    """Guess which skills a task trains from the words in its title."""
    words = re.findall(r"[a-z]+", title.lower())
    return tuple(
        skill
        for skill, keys in _SKILL_KEYWORDS.items()
        if any(word.startswith(key) for word in words for key in keys.split())
    )


def skills_to_text(skills: Iterable[Skill]) -> str:
    """Return skills as stored, such as ``strength,charisma``."""
    chosen = set(skills)
    return ",".join(skill.value for skill in Skill if skill in chosen)


def skills_from_text(text: str) -> tuple[Skill, ...]:
    """Read skills stored by :func:`skills_to_text`."""
    return tuple(Skill(part) for part in text.split(",") if part)


def split_xp(xp: int, skills: Iterable[Skill]) -> dict[Skill, int]:
    """Share ``xp`` evenly between ``skills``, the first ones taking any remainder.

    Args:
        xp: The XP a completion earned.
        skills: The stats its task trains; none at all gives everything to the default.

    Returns:
        Each stat's share, adding up to ``xp``, in the standard order.
    """
    chosen = ordered_skills(skills) or (DEFAULT_SKILL,)
    share, left = divmod(xp, len(chosen))
    return {skill: share + (1 if index < left else 0) for index, skill in enumerate(chosen)}


def ordered_skills(skills: Iterable[Skill]) -> tuple[Skill, ...]:
    """Return ``skills`` without repeats, in the standard order."""
    chosen = set(skills)
    return tuple(skill for skill in Skill if skill in chosen)
