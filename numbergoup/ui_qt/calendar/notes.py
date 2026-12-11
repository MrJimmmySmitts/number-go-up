"""A day's notes in the full calendar (Qt): bullets to read, change, delete and add.

Type a note and press Enter to add it; the field stays ready for the next.
Double-click a note, or right-click it, to change or delete it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QMouseEvent
from PySide6.QtWidgets import QInputDialog, QLabel, QLineEdit, QMenu, QVBoxLayout, QWidget
from sketchkit.palette import Palette

from numbergoup.domain.calendar import CalendarDay
from numbergoup.domain.day_notes import MAX_DAY_NOTE_LENGTH, DayNote
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import CalendarPageHost


class NoteRow(QLabel):
    """One note as a bullet; double-click to change it, right-click for its menu."""

    def __init__(
        self,
        note: DayNote,
        palette: Palette,
        menu: Callable[[QPoint, DayNote], None],
        edit: Callable[[DayNote], None],
    ) -> None:
        """Show ``note``; a right-click calls ``menu``, a double-click ``edit``."""
        super().__init__(f"•  {note.text}")
        self.note = note
        self._edit = edit
        self.setObjectName("noteRow")
        self.setWordWrap(True)
        self.setToolTip(
            card(
                palette,
                "Day note",
                hint="Double-click to change it; right-click to delete it.",
            )
        )
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda point: menu(self.mapToGlobal(point), self.note)
        )

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Change the note."""
        del event  # any double-click
        self._edit(self.note)


class DayNotes(QWidget):
    """The picked day's notes, and a field to write another."""

    def __init__(self, host: CalendarPageHost, parent: QWidget | None = None) -> None:
        """Build the empty list; :meth:`show_day` fills it."""
        super().__init__(parent)
        self.host = host
        self.day: CalendarDay | None = None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        self._rows = QVBoxLayout()
        self._rows.setSpacing(4)
        box.addLayout(self._rows)
        self.field = QLineEdit()
        self.field.setToolTip("Type a note for this day and press Enter")
        self.field.setPlaceholderText("Write a note…")
        self.field.setMaxLength(MAX_DAY_NOTE_LENGTH)
        self.field.returnPressed.connect(self.add)
        box.addWidget(self.field)

    def show_day(self, day: CalendarDay) -> None:
        """Show ``day``'s notes."""
        self.day = day
        while self._rows.count():
            item = self._rows.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.setParent(None)  # gone at once, not at the next event loop
                widget.deleteLater()
        for note in day.notes:
            self._rows.addWidget(NoteRow(note, self.host.colours, self.note_menu, self.edit))

    def rows(self) -> list[NoteRow]:
        """Return the notes shown, in order (for tests)."""
        found = []
        for index in range(self._rows.count()):
            item = self._rows.itemAt(index)
            widget = item.widget() if item is not None else None
            if isinstance(widget, NoteRow):
                found.append(widget)
        return found

    def add(self) -> None:
        """Add the typed note to the day; keep what was typed if it can't be added."""
        if self.day is None or not self.field.text().strip():
            return
        added = self.host.call(self.host.book.calendar.add_note, self.day.day, self.field.text())
        if added is not None:
            self.field.clear()
            self.field.setFocus()

    def note_menu(self, point: QPoint, note: DayNote) -> None:
        """Offer changing or deleting ``note``."""
        menu = QMenu(self)
        for label, command in (
            ("Change…", lambda: self.edit(note)),
            ("Delete", lambda: self.delete(note)),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        menu.exec(point)

    def edit(self, note: DayNote) -> None:
        """Ask for the note's new words."""
        text, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Change the note", "Note:", text=note.text
        )
        if ok:
            self.host.call(self.host.book.calendar.change_note, note.id, text)

    def delete(self, note: DayNote) -> None:
        """Take ``note`` off its day."""
        if self.host.call(self.host.book.calendar.delete_note, note.id) is not None:
            self.host.say("Deleted the note.")
