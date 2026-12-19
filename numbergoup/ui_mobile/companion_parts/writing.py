"""The Write tab's actions: the journal on any day, and the notes.

:class:`Writing` is the part of the companion the Journal and Notes screens use: a
day's bullets and how its journal is doing, adding, changing, moving and deleting
bullets, a bullet made a task, and the notes, saved and deleted as on the computer.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from numbergoup.domain.journal import JournalEntry, JournalState
from numbergoup.domain.notes import Note, NoteColour
from numbergoup.domain.progress import Outcome
from numbergoup.domain.tasks import Task
from numbergoup.service.book import Book
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile


@dataclass(frozen=True)
class JournalDay:
    """A day of the journal: its bullets, how it's doing as a task, and the days written."""

    state: JournalState
    entries: tuple[JournalEntry, ...]
    written: frozenset[date]
    """Every day with bullets (to step between them)."""


def _celebrated(book: Book) -> Outcome | None:
    """Return what the latest journal change earned, if it's to be celebrated."""
    latest = book.journal.last_outcome
    outcome = None if latest is None else latest[1]
    return outcome if outcome and (outcome.new_records or outcome.milestones) else None


class Writing(OpenProfile):
    """The companion's journal and notes (a part of it)."""

    def journal_day(self, day: date) -> JournalDay:
        """Return ``day``'s journal."""
        return self._with_book(
            lambda book: JournalDay(
                book.journal.state(day),
                tuple(book.journal.entries_on(day)),
                frozenset(book.journal.days()),
            )
        )

    def add_bullet(self, day: date, text: str) -> tuple[int, Outcome | None]:
        """Add a bullet at the end of ``day``; return its id, and what it earned if celebrated."""

        def add(book: Book) -> tuple[int, Outcome | None]:
            entries = book.journal.entries_on(day)
            entry = book.journal.add(day, text, entries[-1].id if entries else None)
            return entry.id, _celebrated(book)

        return self._change(add)

    def change_bullet(self, entry_id: int, text: str) -> None:
        """Change what a bullet says."""
        self._change(lambda book: book.journal.update(entry_id, text))

    def move_bullet(self, entry_id: int, day: date) -> None:
        """File a bullet, and the bullets under it, under ``day`` instead."""
        self._change(lambda book: book.journal.move(entry_id, day))

    def delete_bullet(self, entry_id: int) -> None:
        """Delete a bullet and the bullets under it."""
        self._change(lambda book: book.journal.delete_branch(entry_id))

    def bullet_to_task(self, entry_id: int) -> Task:
        """Add a bullet to the task catalogue as a common daily task."""
        return self._change(lambda book: book.tasks.copy_from_journal(entry_id))

    def notes(self) -> list[Note]:
        """Return every note, the most recently changed first."""
        return self._with_book(lambda book: book.notes.all())

    def save_note(
        self,
        note_id: int | None,
        title: str,
        bullets: Iterable[str],
        colour: NoteColour,
        levels: Iterable[int] = (),
    ) -> Note:
        """Make a note (``note_id`` ``None``) or save one's changes, each bullet at its level."""
        kept, kept_levels = tuple(bullets), tuple(levels)
        return self._change(
            lambda book: book.notes.save(note_id, title, kept, colour, kept_levels)
        )

    def delete_note(self, note_id: int) -> None:
        """Delete a note."""
        self._change(lambda book: book.notes.delete(note_id))
