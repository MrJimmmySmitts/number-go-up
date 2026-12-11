"""The Quest Tome: ready-made quests shipped with the app, to add with a click.

Each is a quest file in ``numbergoup/data/quests``, read (and checked) as an
import is, so a broken one is caught by the tests, never shown. Adding one gives
a quest of its own, to change as you like.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from importlib import resources

from numbergoup.domain.quest_file import SUFFIX, QuestPlan, read_quest_text

FOLDER = ("data", "quests")


@dataclass(frozen=True)
class TomeQuest:
    """A ready-made quest: its key (the file's name) and its plan."""

    key: str
    plan: QuestPlan


@functools.cache
def tome() -> tuple[TomeQuest, ...]:
    """Return the Tome's quests, in order of title."""
    folder = resources.files("numbergoup").joinpath(*FOLDER)
    found = [
        TomeQuest(entry.name.removesuffix(SUFFIX), read_quest_text(entry.read_text("utf-8")))
        for entry in folder.iterdir()
        if entry.name.endswith(SUFFIX)
    ]
    return tuple(sorted(found, key=lambda quest: quest.plan.title))


def from_tome(key: str) -> QuestPlan | None:
    """Return the Tome's quest ``key``, or ``None`` if there's none by that name."""
    return next((quest.plan for quest in tome() if quest.key == key), None)
