"""A journal day's bullets on the desktop (Qt): one outline, saved bullet by bullet.

The day is one text, as a note is (:class:`~numbergoup.ui_qt.editors.outline_editor.
OutlineEditor`), so a selection, a copy and Tab work across bullets. The journal keeps
each bullet as its own entry, though, scored and synced on its own: a moment after
typing stops (and on leaving the day), the lines are matched against the bullets as
saved (:func:`~numbergoup.domain.outline_matching.match_lines`), and only the bullets
that changed are saved, added or deleted.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from typing import TYPE_CHECKING, Protocol

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QFocusEvent, QTextBlock
from PySide6.QtWidgets import QMenu

from numbergoup.domain.journal import JournalEntry
from numbergoup.domain.outline import tidy_levels
from numbergoup.domain.outline_matching import match_lines
from numbergoup.ui_qt.editors.outline_editor import OutlineEditor

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import EditorHost

SAVE_DELAY_MS = 700
"""How long after typing stops the day's bullets are saved."""


class JournalSide(Protocol):
    """What the journal's outline asks of the panel it's in."""

    day: date

    def update_count(self) -> None:
        """Show the day's bullet count and tier again."""

    def copy_to_tasks(self, entry_id: int) -> None:
        """Add a bullet to the task catalogue."""

    def ask_move(self, entry_id: int) -> None:
        """Ask which day to move a bullet (and those under it) to, and move them."""

    def delete_branch(self, entry_id: int) -> None:
        """Delete a bullet and those under it."""


class JournalOutline(OutlineEditor):
    """A day's journal bullets as one outline, each saved as its own entry."""

    def __init__(self, host: EditorHost, side: JournalSide) -> None:
        """Edit the bullets of ``side``'s day, saving them through ``host``."""
        super().__init__(host.colours)
        self._host = host
        self._side = side
        self.saved: list[JournalEntry] = []
        """The day's bullets as last saved, in order."""
        self._lines: list[JournalEntry | None] = []  # each line's bullet (None: not saved)
        self.setPlaceholderText("Start writing…  (Tab puts a bullet under the one above)")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.save)
        self.textChanged.connect(lambda: self._timer.start(SAVE_DELAY_MS))

    def show_entries(self, entries: Iterable[JournalEntry]) -> None:
        """Show these saved bullets, with nothing waiting to be saved."""
        self._timer.stop()
        self.saved = list(entries)
        self._lines = list(self.saved)
        self.set_outline((entry.level, entry.text) for entry in self.saved)

    def save(self) -> None:
        """Save what changed since the last save: bullets edited, added and deleted."""
        self._timer.stop()
        lines = _typed_lines(self.outline())
        matching = match_lines([entry.text for entry in self.saved], [t for _, t in lines])
        journal = self._host.book.journal
        for index in matching.gone:
            self._host.call(journal.delete, self.saved[index].id)
        lines_saved: list[JournalEntry | None] = []
        for (level, text), match in zip(lines, matching.kept, strict=True):
            entry: JournalEntry | None
            if match is None:
                after = next((found.id for found in reversed(lines_saved) if found), None)
                entry = self._host.call(journal.add, self._side.day, text, after, level)
            else:
                entry = self.saved[match]
                if (entry.text, entry.level) != (text, level):
                    saved = self._host.call(journal.update, entry.id, text, level)
                    if saved is not None:  # (the window's call gives True for nothing back)
                        entry = replace(entry, text=text, level=level)
            lines_saved.append(entry)
        self._lines = lines_saved
        kept = [entry for entry in lines_saved if entry is not None]
        if kept != self.saved:
            self.saved = kept
            self._side.update_count()

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802 - Qt's name
        """Leaving the day's bullets saves them."""
        super().focusOutEvent(event)
        self.save()

    def bullet_actions(self, menu: QMenu, block: QTextBlock) -> None:
        """Offer adding a saved bullet to the tasks, moving it, or deleting it."""
        self.save()
        entry = self._entry_in(block)
        if entry is None:  # nothing saved there yet
            super().bullet_actions(menu, block)
            return
        side, entry_id = self._side, entry.id
        for label, command in (
            ("Add to the task catalogue", side.copy_to_tasks),
            ("Move to another day…", side.ask_move),
            ("", None),
            ("Delete bullet", side.delete_branch),
        ):
            if command is None:
                menu.addSeparator()
                continue
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run(entry_id))
            menu.addAction(action)

    def _entry_in(self, block: QTextBlock) -> JournalEntry | None:
        """Return the saved bullet in ``block``, if it is one (call just after saving)."""
        outline = self.outline()
        if not outline[block.blockNumber()][1].strip():
            return None
        return self._lines[len(_typed_lines(outline[: block.blockNumber()]))]


def _typed_lines(outline: Iterable[tuple[int, str]]) -> list[tuple[int, str]]:
    """Return the bullets (level, text) worth saving: tidied, and none empty."""
    lines = [(level, " ".join(text.split())) for level, text in outline]
    lines = [(level, text) for level, text in lines if text]
    levels = tidy_levels(level for level, _ in lines)
    return [(level, text) for level, (_, text) in zip(levels, lines, strict=True)]
