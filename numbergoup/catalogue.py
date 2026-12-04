"""The default tasks (the routine survey's suggestions) and the rules for picking tasks."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from importlib import resources

from numbergoup.domain.categories import CATEGORY_KEYWORDS, Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.routine import QUESTIONS
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.domain.skills import Skill


@dataclass(frozen=True)
class CatalogueItem:
    """One default task."""

    title: str
    category: Category
    rarity: Rarity
    skills: tuple[Skill, ...]
    starter: bool
    question: str
    """The key of the routine survey question it's suggested for."""
    weekday: int = 0
    """For a weekly task, the bit of the day it's usually done (0 if none)."""


_RARITY_CODES = {
    "c": Rarity.COMMON,
    "u": Rarity.UNCOMMON,
    "r": Rarity.RARE,
    "e": Rarity.EPIC,
    "l": Rarity.LEGENDARY,
}
_SKILL_CODES = {skill.short: skill for skill in Skill}
_DAY_CODES = {f"@{name}": 1 << index for index, name in enumerate(WEEKDAY_NAMES)}
_QUESTION_KEYS = {question.key for question in QUESTIONS}


def parse_catalogue(text: str) -> tuple[CatalogueItem, ...]:
    """Read the default tasks.

    The format is a ``[question]`` heading (a routine survey question's key)
    followed by one task per line: a rarity letter (c, u, r, e, l), the
    category, the skill tags, an optional usual day (``@Mon`` to ``@Sun``),
    then the title. A leading ``*`` marks a starter.

    Raises:
        ValueError: If a heading isn't a question, or a line has no title.
    """
    items: list[CatalogueItem] = []
    question = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            question = line.strip("[]")
            if question not in _QUESTION_KEYS:
                raise ValueError(f"no routine question called {question!r}")
            continue
        if not question:
            raise ValueError(f"{line!r} comes before any [question] heading")
        starter = line.startswith("*")
        code, category, *rest = line.lstrip("*").split(" ")
        skills: list[Skill] = []
        while rest and rest[0] in _SKILL_CODES:
            skills.append(_SKILL_CODES[rest.pop(0)])
        weekday = _DAY_CODES[rest.pop(0)] if rest and rest[0] in _DAY_CODES else 0
        if not rest:
            raise ValueError(f"{line!r} has no title")
        items.append(
            CatalogueItem(
                " ".join(rest),
                Category(category),
                _RARITY_CODES[code],
                tuple(skills),
                starter,
                question,
                weekday,
            )
        )
    return tuple(items)


CATALOGUE_FILE = "catalogue.txt"


def load_catalogue_text() -> str:
    """Return the default tasks file, shipped in ``numbergoup/data``."""
    return (
        resources.files("numbergoup").joinpath("data", CATALOGUE_FILE).read_text(encoding="utf-8")
    )


_CATALOGUE_TEXT = load_catalogue_text()
CATALOGUE = parse_catalogue(_CATALOGUE_TEXT)
_CATALOGUE_BY_TITLE = {item.title.casefold(): item for item in CATALOGUE}


def catalogue_item(title: str) -> CatalogueItem | None:
    """Return the default task called ``title`` (any case or spacing), or ``None``."""
    return _CATALOGUE_BY_TITLE.get(" ".join(title.split()).casefold())


def guess_category(title: str) -> Category:
    """Work out a task's category from the catalogue or the words in its title."""
    known = catalogue_item(title)
    if known is not None:
        return known.category
    words = re.findall(r"[a-z]+", title.lower())
    for category, keys in CATEGORY_KEYWORDS.items():
        if any(word.startswith(key) for word in words for key in keys.split()):
            return category
    return Category.OTHER


REGULAR_WINDOW_DAYS = 60
CHALLENGE_COUNT = 4
CHALLENGE_WEIGHTS = {
    Rarity.COMMON: 1.0,
    Rarity.UNCOMMON: 2.0,
    Rarity.RARE: 3.0,
    Rarity.EPIC: 2.0,
    Rarity.LEGENDARY: 1.0,
}
JOURNAL_TASK_TITLE = "Keep the journal"


# Default tasks get the same uid on every device, so copies made separately still match.
_UID_NAMESPACE = uuid.UUID("6f1d6f2e-3b8e-5a4c-9d1e-6e756d626572")
JOURNAL_TASK_UID = uuid.uuid5(_UID_NAMESPACE, "journal-task").hex


def fixed_uid(title: str) -> str:
    """Return the uid a built-in task called ``title`` has (or had, in an older catalogue)."""
    return uuid.uuid5(_UID_NAMESPACE, title.casefold()).hex


def catalogue_uid(title: str) -> str | None:
    """Return the fixed uid of the default task called ``title`` (``None`` if there isn't one)."""
    item = catalogue_item(title)
    return None if item is None else fixed_uid(item.title)
