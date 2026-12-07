"""Legacy: the six stats tasks once trained, and guessing them from a title.

The stats are no longer shown or used: a task pays coin and XP by its rarity
alone (see ``docs/town-square.md``). They're kept because every task still
stores them, in the database and in what syncs, so older copies of the app keep
working and the stats can come back in another form. New tasks still get them
guessed from their titles, so nothing made now is left without.

Each stat covers one area of daily life. They were once the six D&D
attributes; the values stored are still those first names.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from enum import Enum


class Skill(str, Enum):
    """The six stats that tasks train. Each value is the key stored for it."""

    MIGHT = "strength"
    VIGOUR = "constitution"
    WITS = "intelligence"
    HEARTH = "dexterity"
    SPIRIT = "wisdom"
    KINSHIP = "charisma"

    @property
    def label(self) -> str:
        """Return the full name, such as ``Might``."""
        return self.name.capitalize()

    @property
    def short(self) -> str:
        """Return the three-letter tag, such as ``MGT``."""
        return _SKILL_SHORT[self]

    @property
    def blurb(self) -> str:
        """Return what kind of task trains this stat."""
        return _SKILL_BLURBS[self]


DEFAULT_SKILL = Skill.HEARTH
"""The stat a task gets when nothing in its title suggests one."""

_SKILL_SHORT = {
    Skill.MIGHT: "MGT",
    Skill.VIGOUR: "VIG",
    Skill.WITS: "WIT",
    Skill.HEARTH: "HRT",
    Skill.SPIRIT: "SPR",
    Skill.KINSHIP: "KIN",
}

_SKILL_BLURBS = {
    Skill.MIGHT: "exercise, movement and sport",
    Skill.VIGOUR: "sleep, food, water, medication and hygiene",
    Skill.WITS: "work, study, reading and learning",
    Skill.HEARTH: "chores, cooking, errands, admin and bills",
    Skill.SPIRIT: "rest, mindfulness, journaling and hobbies",
    Skill.KINSHIP: "friends, family, calls and kindness",
}


_SKILL_KEYWORDS = {
    Skill.MIGHT: (
        "walk run jog gym park swim bike cycl ride lift workout exercise hike stretch "
        "push squat steps train sport marathon climb surf kayak paddle"
    ),
    Skill.VIGOUR: (
        "sleep water drink eat meal veg fruit doctor dentist medic vitamin bed health "
        "breakfast lunch dinner screen shower bath teeth floss skincare pill nap"
    ),
    Skill.WITS: (
        "code coding program python java learn study read book course research write project "
        "debug docs portfolio tutorial ship certif report essay work"
    ),
    Skill.HEARTH: (
        "cook bake clean tidy fix repair build wash laundry dish mow vacuum garden plan budget "
        "invoice tax admin financ bill declutter organis organiz schedule shop grocer errand pay"
    ),
    Skill.SPIRIT: (
        "journal reflect meditat rest relax yoga breath paint draw photo craft sew guitar "
        "piano music bird hobby nature gratitude grateful therapy"
    ),
    Skill.KINSHIP: (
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
    """Return skills as stored, such as ``strength,charisma`` (Might and Kinship)."""
    chosen = set(skills)
    return ",".join(skill.value for skill in Skill if skill in chosen)


def skills_from_text(text: str) -> tuple[Skill, ...]:
    """Read skills stored by :func:`skills_to_text`."""
    return tuple(Skill(part) for part in text.split(",") if part)


def ordered_skills(skills: Iterable[Skill]) -> tuple[Skill, ...]:
    """Return ``skills`` without repeats, in the standard order."""
    chosen = set(skills)
    return tuple(skill for skill in Skill if skill in chosen)
