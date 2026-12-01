"""The six skills tasks train, and guessing them from a title."""

from __future__ import annotations

import re
from collections.abc import Iterable
from enum import Enum


class Skill(str, Enum):
    """The six attributes that tasks train."""

    STRENGTH = "strength"
    DEXTERITY = "dexterity"
    CONSTITUTION = "constitution"
    INTELLIGENCE = "intelligence"
    WISDOM = "wisdom"
    CHARISMA = "charisma"

    @property
    def label(self) -> str:
        """Return the full name, such as ``Strength``."""
        return self.value.capitalize()

    @property
    def short(self) -> str:
        """Return the three-letter tag, such as ``STR``."""
        return self.value[:3].upper()

    @property
    def blurb(self) -> str:
        """Return what kind of task trains this skill."""
        return _SKILL_BLURBS[self]


_SKILL_BLURBS = {
    Skill.STRENGTH: "exercise and physical effort",
    Skill.DEXTERITY: "making, fixing, cooking and hands-on skills",
    Skill.CONSTITUTION: "health, rest and looking after yourself",
    Skill.INTELLIGENCE: "learning, coding and focused work",
    Skill.WISDOM: "planning, money, reflection and journaling",
    Skill.CHARISMA: "people, networking and socialising",
}


_SKILL_KEYWORDS = {
    Skill.STRENGTH: (
        "walk run jog gym dog park swim bike cycl ride lift workout exercise hike stretch "
        "yoga push squat steps train sport marathon"
    ),
    Skill.DEXTERITY: (
        "cook bake clean tidy fix repair build paint draw photo camera garden craft sew wash "
        "laundry dish guitar piano bird mow vacuum"
    ),
    Skill.CONSTITUTION: (
        "sleep water drink eat meal veg fruit doctor dentist medic vitamin rest bed health "
        "breakfast lunch dinner screen"
    ),
    Skill.INTELLIGENCE: (
        "code coding program python java learn study read book course research write project "
        "debug docs portfolio tutorial ship certif"
    ),
    Skill.WISDOM: (
        "plan budget invoice tax review journal reflect meditat organis organiz schedule admin "
        "financ bill goal declutter"
    ),
    Skill.CHARISMA: (
        "call friend family mum dad meet network client email messag social party chat visit "
        "linkedin apply interview pitch catch host"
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
    """Return skills as stored in the database: ``strength,charisma``."""
    chosen = set(skills)
    return ",".join(skill.value for skill in Skill if skill in chosen)


def skills_from_text(text: str) -> tuple[Skill, ...]:
    """Read skills stored by :func:`skills_to_text`."""
    return tuple(Skill(part) for part in text.split(",") if part)


def ordered_skills(skills: Iterable[Skill]) -> tuple[Skill, ...]:
    """Return ``skills`` without repeats, in the standard order."""
    chosen = set(skills)
    return tuple(skill for skill in Skill if skill in chosen)
