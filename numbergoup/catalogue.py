"""The built-in catalogue of life tasks and the rules for picking from it."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from importlib import resources

from numbergoup.domain.categories import CATEGORY_KEYWORDS, Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill


@dataclass(frozen=True)
class CatalogueItem:
    """One built-in task."""

    title: str
    category: Category
    rarity: Rarity
    skills: tuple[Skill, ...]
    starter: bool


_RARITY_CODES = {
    "c": Rarity.COMMON,
    "u": Rarity.UNCOMMON,
    "r": Rarity.RARE,
    "e": Rarity.EPIC,
    "l": Rarity.LEGENDARY,
}
_SKILL_CODES = {skill.short: skill for skill in Skill}


def parse_catalogue(text: str) -> tuple[CatalogueItem, ...]:
    """Read the built-in catalogue.

    The format is a ``[category]`` heading followed by one task per line:
    a rarity letter (c, u, r, e, l), the skill tags, then the title. A leading
    ``*`` marks a task that starts in My tasks on a brand-new database.
    """
    items: list[CatalogueItem] = []
    category = Category.OTHER
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            category = Category(line.strip("[]"))
            continue
        starter = line.startswith("*")
        code, *rest = line.lstrip("*").split(" ")
        skills: list[Skill] = []
        while rest and rest[0] in _SKILL_CODES:
            skills.append(_SKILL_CODES[rest.pop(0)])
        items.append(
            CatalogueItem(" ".join(rest), category, _RARITY_CODES[code], tuple(skills), starter)
        )
    return tuple(items)


CATALOGUE_FILE = "catalogue.txt"


def load_catalogue_text() -> str:
    """Return the built-in catalogue file, shipped in ``numbergoup/data``."""
    return (
        resources.files("numbergoup").joinpath("data", CATALOGUE_FILE).read_text(encoding="utf-8")
    )


_CATALOGUE_TEXT = load_catalogue_text()
CATALOGUE = parse_catalogue(_CATALOGUE_TEXT)
_CATALOGUE_BY_TITLE = {item.title.casefold(): item for item in CATALOGUE}


def guess_category(title: str) -> Category:
    """Work out a task's category from the catalogue or the words in its title."""
    known = _CATALOGUE_BY_TITLE.get(" ".join(title.split()).casefold())
    if known is not None:
        return known.category
    words = re.findall(r"[a-z]+", title.lower())
    for category, keys in CATEGORY_KEYWORDS.items():
        if any(word.startswith(key) for word in words for key in keys.split()):
            return category
    return Category.OTHER


REGULAR_WINDOW_DAYS = 60
REGULAR_MINIMUM = 8
CHALLENGE_COUNT = 4
CHALLENGE_WEIGHTS = {
    Rarity.COMMON: 1.0,
    Rarity.UNCOMMON: 2.0,
    Rarity.RARE: 3.0,
    Rarity.EPIC: 2.0,
    Rarity.LEGENDARY: 1.0,
}
JOURNAL_TASK_TITLE = "Keep the journal"


# Built-in tasks get the same uid on every device, so copies made separately still match.
_UID_NAMESPACE = uuid.UUID("6f1d6f2e-3b8e-5a4c-9d1e-6e756d626572")
JOURNAL_TASK_UID = uuid.uuid5(_UID_NAMESPACE, "journal-task").hex


def catalogue_uid(title: str) -> str | None:
    """Return the fixed uid of the built-in task called ``title``, or ``None`` if there isn't one."""
    item = _CATALOGUE_BY_TITLE.get(title.casefold())
    return None if item is None else uuid.uuid5(_UID_NAMESPACE, item.title.casefold()).hex
