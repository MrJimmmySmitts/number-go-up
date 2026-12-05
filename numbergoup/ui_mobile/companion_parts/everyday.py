"""The everyday screens' actions: Today, Records, the journal, and sound.

:class:`Everyday` is the part of the companion the Today and Records screens
and the top bar's sound button use: what they show, completing and undoing
tasks, adding one or a journal bullet, and the open profile's sound setting.
"""

from __future__ import annotations

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.service.book import Book
from numbergoup.sound import MAX_VOLUME, clamp_volume
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile
from numbergoup.ui_mobile.today import Today, records_of, today_of

SOUND_SETTING = "sound"  # as on the desktop
VOLUME_SETTING = "sound.volume"


def _last_bullet(book: Book) -> int | None:
    """Return the id of today's last journal bullet (a new one goes after it), if any."""
    entries = book.journal.entries_on(book.today())
    return entries[-1].id if entries else None


class Everyday(OpenProfile):
    """The companion's everyday actions (a part of it)."""

    def sound_settings(self) -> tuple[bool, int]:
        """Return whether sound is on for the open profile, and its volume (0 to 100)."""
        return self._with_book(
            lambda book: (
                bool(book.setting(SOUND_SETTING, True)),
                clamp_volume(book.setting(VOLUME_SETTING, MAX_VOLUME)),
            )
        )

    def set_sound(self, on: bool) -> None:
        """Turn sound on or off for the open profile."""
        self._change(lambda book: book.set_setting(SOUND_SETTING, on))

    def today(self) -> Today:
        """Return what the Today screen shows."""
        return self._with_book(today_of)

    def records(self) -> list[tuple[str, str]]:
        """Return what the Records screen shows."""
        return self._with_book(records_of)

    def complete(self, task_id: int) -> Outcome:
        """Log a task done today."""
        return self._change(lambda book: book.tasks.log(task_id))

    def undo(self, task_id: int) -> None:
        """Take back today's completion of a task."""
        self._change(lambda book: book.tasks.undo_log(task_id))

    def quick_add(self, title: str) -> None:
        """Add a common task, guessing its skills; it joins today's list."""
        skills = suggest_skills(title) or (DEFAULT_SKILL,)
        self._change(lambda book: book.tasks.add(title, Rarity.COMMON, skills))

    def add_journal(self, text: str) -> None:
        """Add a bullet to today's journal."""
        self._change(lambda book: book.journal.add(book.today(), text, _last_bullet(book)))
