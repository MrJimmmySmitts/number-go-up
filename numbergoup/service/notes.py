"""Notes: titled lists of bullets, saved by colour."""

from __future__ import annotations

from collections.abc import Iterable

from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import Note, NoteColour, clean_note
from numbergoup.service.hub import TOPIC_NOTES, Hub
from numbergoup.storage.notes import NoteStore


class NoteService:
    """Lists, saves and deletes notes."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s database."""
        self._hub = hub
        self._note_store = NoteStore(hub.database)

    def all(self) -> list[Note]:
        """Return every note, most recently changed first."""
        return self._note_store.notes()

    def save(
        self,
        note_id: int | None,
        title: str,
        bullets: Iterable[str],
        colour: NoteColour,
        levels: Iterable[int] = (),
    ) -> Note:
        """Create a note (``note_id`` is ``None``) or update an existing one.

        Each bullet is at the level at its place in ``levels`` (0 past its end).
        """
        clean_title, kept, kept_levels = clean_note(title, bullets, levels)
        if note_id is None:
            note = self._note_store.insert_note(clean_title, kept, kept_levels, colour)
        else:
            if self._note_store.note(note_id) is None:
                raise UserError("That note no longer exists.")
            self._note_store.update_note(note_id, clean_title, kept, kept_levels, colour)
            updated = self._note_store.note(note_id)
            assert updated is not None
            note = updated
        self._hub.notify(TOPIC_NOTES)
        return note

    def delete(self, note_id: int) -> None:
        """Remove a note."""
        if self._note_store.note(note_id) is None:
            raise UserError("That note no longer exists.")
        self._note_store.delete_note(note_id)
        self._hub.notify(TOPIC_NOTES)
