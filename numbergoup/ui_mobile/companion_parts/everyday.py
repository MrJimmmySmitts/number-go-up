"""The everyday screens' actions: the Town Square and its board, Records, the journal, sound.

:class:`Everyday` is the part of the companion the Town Square and Records screens
and the top bar's sound button use: what they show, the board's view and a new set
of challenges, completing and undoing tasks, adding one or a journal bullet, and the
open profile's sound setting.
"""

from __future__ import annotations

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.pocket.board import VIEW_SETTING, Board, board_of, view_or_daily
from numbergoup.pocket.today import Today, records_of, today_of
from numbergoup.service.book import Book
from numbergoup.sound import MAX_VOLUME, clamp_volume
from numbergoup.sound.packs import PACK_SETTING, Pack, usable, won
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile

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

    def sound_pack(self) -> Pack:
        """Return the sound pack chosen on this phone, if the character has won it; else Tavern."""
        return self._with_book(
            lambda book: usable(book.setting(PACK_SETTING, None), book.progress.character().level)
        )

    def next_sound_pack(self) -> Pack:
        """Move on to the next sound pack the character has won (round to Tavern); return it."""

        def step(book: Book) -> Pack:
            packs = won(book.progress.character().level)
            current = usable(book.setting(PACK_SETTING, None), book.progress.character().level)
            chosen = packs[(packs.index(current) + 1) % len(packs)]
            book.set_setting(PACK_SETTING, chosen.value)
            return chosen

        return self._with_book(step)

    def set_sound(self, on: bool) -> None:
        """Turn sound on or off for the open profile."""
        self._change(lambda book: book.set_setting(SOUND_SETTING, on))

    def today(self) -> Today:
        """Return what the Town Square shows above its board, and the board's Daily view."""
        return self._with_book(today_of)

    def board(self) -> Board:
        """Return the board's Weekly and Challenges views."""
        return self._with_book(board_of)

    def board_view(self) -> str:
        """Return the board's view on this phone (one of ``BOARD_VIEWS``), at first Daily."""
        return self._with_book(lambda book: view_or_daily(book.setting(VIEW_SETTING, None)))

    def set_board_view(self, view: str) -> None:
        """Remember ``view`` as the board's view on this phone (anything else reads as Daily)."""
        self._with_book(lambda book: book.set_setting(VIEW_SETTING, view_or_daily(view)))

    def new_challenges(self) -> None:
        """Deal a new set of today's challenges (the computer deals the same set)."""
        self._change(lambda book: book.challenges.reroll())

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
