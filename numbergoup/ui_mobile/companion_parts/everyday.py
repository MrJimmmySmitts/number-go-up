"""The everyday screens' actions: the Town Square and its board, Records, the journal, sound.

:class:`Everyday` is the part of the companion the Town Square and Records screens
and the top bar's sound button use: what they show, the board's list and side, a new set
of challenges, completing and undoing tasks, adding one or a journal bullet, and the
open profile's sound setting.
"""

from __future__ import annotations

from numbergoup.catalogue import CatalogueItem
from numbergoup.domain.charts import Chart, Period
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.pocket.board import (
    SIDE_SETTING,
    VIEW_SETTING,
    Board,
    board_of,
    list_or_daily,
    side_or_quest,
)
from numbergoup.pocket.glance import Glance, glance_of
from numbergoup.pocket.records import Section, number_sections, record_sections, secret_sections
from numbergoup.pocket.square import FOLDED_SETTING, LIMIT_SETTING, SECTIONS, limit_or_default
from numbergoup.pocket.today import Today, today_of
from numbergoup.service.book import Book
from numbergoup.shelf.records import game_section
from numbergoup.sound import MAX_VOLUME, clamp_volume
from numbergoup.sound.packs import PACK_SETTING, Pack, usable, won
from numbergoup.square.fold import folded_of, to_stored, toggled
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile

SOUND_SETTING = "sound"  # as on the desktop
VOLUME_SETTING = "sound.volume"


def _last_bullet(book: Book) -> int | None:
    """Return the id of today's last journal bullet (a new one goes after it), if any."""
    entries = book.journal.entries_on(book.today())
    return entries[-1].id if entries else None


def _games(book: Book) -> Section:
    """Return the Side Quest games' records, from every synced game."""
    return game_section(book.arcade.scores())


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

    def glance(self) -> Glance:
        """Return the Town Square's widgets: coming up, the latest note, the Coffers."""
        return self._with_book(glance_of)

    def board(self) -> Board:
        """Return the board's Weekly and Challenges views."""
        return self._with_book(board_of)

    def board_list(self) -> str:
        """Return the board's list on this phone (one of ``LISTS``), at first the Dailies."""
        return self._with_book(lambda book: list_or_daily(book.setting(VIEW_SETTING, None)))

    def set_board_list(self, key: str) -> None:
        """Remember ``key`` as the board's list on this phone (anything else: the Dailies)."""
        self._with_book(lambda book: book.set_setting(VIEW_SETTING, list_or_daily(key)))

    def board_side(self) -> str:
        """Return what shows above the list while there's a Main Quest (one of ``SIDES``)."""
        return self._with_book(lambda book: side_or_quest(book.setting(SIDE_SETTING, None)))

    def set_board_side(self, side: str) -> None:
        """Remember ``side`` above the list on this phone (anything else: the Main Quest)."""
        self._with_book(lambda book: book.set_setting(SIDE_SETTING, side_or_quest(side)))

    def board_limit(self) -> int:
        """Return how many tasks the board's list shows before Show all, on this phone."""
        return self._with_book(lambda book: limit_or_default(book.setting(LIMIT_SETTING, None)))

    def set_board_limit(self, limit: int) -> None:
        """Remember ``limit`` for the board's list on this phone (anything else: the default)."""
        self._with_book(lambda book: book.set_setting(LIMIT_SETTING, limit_or_default(limit)))

    def folded(self) -> frozenset[str]:
        """Return the Town Square's sections folded on this phone."""
        return self._with_book(lambda book: folded_of(book.setting(FOLDED_SETTING, []), SECTIONS))

    def fold(self, section: str) -> frozenset[str]:
        """Fold ``section`` of the Town Square, or unfold it if it's folded; return the folds."""

        def step(book: Book) -> frozenset[str]:
            folds = folded_of(book.setting(FOLDED_SETTING, []), SECTIONS)
            folds = toggled(folds, section) & frozenset(SECTIONS)
            book.set_setting(FOLDED_SETTING, to_stored(folds))
            return folds

        return self._with_book(step)

    def new_challenges(self) -> None:
        """Deal a new set of today's challenges (the computer deals the same set)."""
        self._change(lambda book: book.challenges.reroll())

    def suggestions(self) -> list[CatalogueItem]:
        """Return today's suggestions for once the dailies are done (the computer's too)."""
        return self._with_book(lambda book: book.suggestions.today())

    def more_suggestions(self) -> None:
        """Deal other suggestions for today."""
        self._change(lambda book: book.suggestions.reroll())

    def do_suggestion(self, title: str) -> Outcome:
        """Add suggestion ``title`` to the tasks and log it done today."""
        return self._change(lambda book: book.suggestions.do(title))

    def records(self) -> list[Section]:
        """Return what the Records screen shows: every record, the games' last."""
        return self._with_book(lambda book: [*record_sections(book), _games(book)])

    def numbers(self) -> list[Section]:
        """Return what Records' Numbers shows: everything counted."""
        return self._with_book(number_sections)

    def charts(self, period: Period) -> list[Chart]:
        """Return Records' charts for ``period``, up to today, as the desktop shows them."""
        return self._with_book(lambda book: book.charts.charts(period, book.today()))

    def secrets(self) -> list[Section]:
        """Return what Records' Secrets shows: the secrets found, and ``???`` for the rest."""
        return self._with_book(secret_sections)

    def complete(self, task_id: int) -> Outcome:
        """Log a task done today."""
        return self._change(lambda book: book.tasks.log(task_id))

    def undo(self, task_id: int) -> None:
        """Take back today's completion of a task."""
        self._change(lambda book: book.tasks.undo_log(task_id))

    def quick_add(self, title: str) -> int:
        """Add a common task, guessing its skills; it joins today's list. Return its id."""
        skills = suggest_skills(title) or (DEFAULT_SKILL,)
        return self._change(lambda book: book.tasks.add(title, Rarity.COMMON, skills)).id

    def count(self, counter: str) -> Outcome | None:
        """Count one more of ``counter`` (a tap, a screen ...); return a milestone it reached.

        Without the profile's lock, so a tap never waits for a sync: counting only
        touches memory (:meth:`~numbergoup.service.usage.UsageService.count`).
        """
        book = self._book
        return None if book is None else book.usage.count(counter)

    @property
    def counting(self) -> bool:
        """Return whether what's done in the app is counted (``False`` with no profile open)."""
        book = self._book
        return book is not None and book.usage.counting

    def set_counting(self, on: bool) -> None:
        """Count what's done in the app, or stop (on every linked device, once synced)."""
        self._change(lambda book: book.usage.set_counting(on))

    def save_counts(self) -> None:
        """Save what's been counted (if a profile is open)."""
        with self._lock:
            if self._book is not None:
                self._book.usage.save()

    def add_journal(self, text: str) -> Outcome | None:
        """Add a bullet to today's journal; return what it earned, if it's to be celebrated.

        That's a record it broke or a milestone it reached (a streak, the words written).
        """

        def add(book: Book) -> Outcome | None:
            book.journal.add(book.today(), text, _last_bullet(book))
            latest = book.journal.last_outcome
            outcome = None if latest is None else latest[1]
            return outcome if outcome and (outcome.new_records or outcome.milestones) else None

        return self._change(add)
