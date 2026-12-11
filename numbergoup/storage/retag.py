"""Moving tasks onto other stats when the stats change (schemas 8 and 15).

Schema 15 brought back D&D's names. Hearth became Dexterity, but its admin and money
tasks went to Intelligence: :func:`admin_to_intelligence`.

Schema 8 moved built-in tasks onto the six stats as they were then.

When the stats became Might, Vigour, Wits, Hearth, Spirit and Kinship, each old
stat was renamed to one new one, so saved data reads the same. Some built-in
tasks fit a different stat better, though: admin and money moved from Wisdom
(now Spirit) to Hearth, crafts and hobbies from Dexterity (now Hearth) to
Spirit, and so on. ``data/retag-v8.txt`` lists them (by their titles in the
catalogue of the time, most of which the default tasks no longer have). A profile's copy is
changed only if it still has the stats it was given, so a task the user
re-tagged stays as they left it. Past XP stays with the stat that earned it.
"""

from __future__ import annotations

import sqlite3
from importlib import resources

from numbergoup.catalogue import fixed_uid
from numbergoup.domain.skills import Skill, skills_from_text, skills_to_text

RETAG_FILE = "retag-v8.txt"
_BY_SHORT = {
    "MGT": Skill.STRENGTH,
    "HRT": Skill.DEXTERITY,
    "VIG": Skill.CONSTITUTION,
    "WIT": Skill.INTELLIGENCE,
    "SPR": Skill.WISDOM,
    "KIN": Skill.CHARISMA,
}
"""The tags the stats had when the file was written (Might, Hearth...), not today's."""


def parse_retags(text: str) -> list[tuple[str, frozenset[Skill], tuple[Skill, ...]]]:
    """Read ``(title, stats before, stats after)`` from the retag file's text."""
    retags = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tags, title = line.split(" | ", 1)
        before, after = tags.split(" > ")
        retags.append(
            (
                title,
                frozenset(_BY_SHORT[tag] for tag in before.split()),
                tuple(_BY_SHORT[tag] for tag in after.split()),
            )
        )
    return retags


def retag_catalogue(connection: sqlite3.Connection) -> None:
    """Give built-in tasks their new stats, unless the user changed them."""
    text = resources.files("numbergoup").joinpath("data", RETAG_FILE).read_text(encoding="utf-8")
    for title, before, after in parse_retags(text):
        for row in connection.execute(
            "SELECT id, skills FROM tasks WHERE uid = ?", (fixed_uid(title),)
        ).fetchall():
            if frozenset(skills_from_text(row["skills"])) == before:
                connection.execute(
                    "UPDATE tasks SET skills = ? WHERE id = ?", (skills_to_text(after), row["id"])
                )


MOVED_CATEGORIES = ("admin", "money")
"""The categories whose tasks train Intelligence rather than Dexterity from schema 15."""


def admin_to_intelligence(connection: sqlite3.Connection) -> None:
    """Move admin and money tasks from Dexterity to Intelligence.

    Every such task moves, the user's own included: Dexterity is now chores and
    handiwork, and an admin task on it was nearly always put there by a guess. A task
    on other stats (one the user put elsewhere) is left as it is. Past XP stays with
    the stat that earned it.
    """
    marks = ", ".join("?" for _ in MOVED_CATEGORIES)
    rows = connection.execute(
        f"SELECT id, skills FROM tasks WHERE category IN ({marks})",  # noqa: S608 - only ? marks  # nosec B608
        MOVED_CATEGORIES,
    ).fetchall()
    for row in rows:
        skills = skills_from_text(row["skills"])
        if Skill.DEXTERITY not in skills:
            continue
        moved = [Skill.INTELLIGENCE if skill is Skill.DEXTERITY else skill for skill in skills]
        connection.execute(
            "UPDATE tasks SET skills = ? WHERE id = ?", (skills_to_text(moved), row["id"])
        )
