"""The notes panel (Qt): the note being edited, and the saved notes beside it."""

from __future__ import annotations

import contextlib
import functools
import sqlite3
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QContextMenuEvent, QMouseEvent
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import CORNER_M, SPACE_L, SPACE_M, SPACE_S, SPACE_XL, SPACE_XS, TITLE_MEDIUM
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import Note, NoteColour
from numbergoup.domain.text import short_date
from numbergoup.ui_qt.editors.bullet_editor import BulletEditor, BulletRow
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.banner import with_banner
from numbergoup.ui_qt.widgets.icons import dot_icon

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import EditorHost

COLOUR_SETTING = "notes.colour"


def note_border(colour: NoteColour, palette: Palette) -> str:
    """Return the border colour of a note (the paper itself is a neutral highlight)."""
    return {
        NoteColour.BLUE: "#60A5FA",
        NoteColour.GREEN: palette.green,
        NoteColour.PINK: "#F472B6",
        NoteColour.PURPLE: palette.purple,
    }[colour]


class NoteEditor(BulletEditor):
    """A note's bullets: the note is saved as a whole, so edits just mark it unsaved."""

    def __init__(self, panel: NotesPanel) -> None:
        """Edit the bullets of ``panel``'s note."""
        super().__init__(panel.host.colours)
        self._panel = panel

    def edited(self, row: BulletRow) -> None:
        """Typing makes the note unsaved."""
        if row.value() != row.saved_text:
            self._panel.mark_dirty()

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Leaving an empty bullet removes it; changed text marks the note unsaved."""
        if row not in self.rows:
            return
        if (
            finishing
            and not row.value().strip()
            and (len(self.rows) > 1 or self._panel.title_text().strip())
        ):
            self.remove(row)
            return
        if row.value() != row.saved_text:
            row.saved_text = row.value()
            self._panel.mark_dirty()

    def discard(self, row: BulletRow) -> None:
        """Removing a bullet makes the note unsaved."""
        del row  # the note is saved as a whole, so which bullet doesn't matter
        self._panel.mark_dirty()

    def row_menu(self, position: QPoint, row: BulletRow) -> None:
        """Offer deleting the bullet."""
        menu = QMenu(self)
        action = QAction("Delete bullet", menu)
        action.triggered.connect(lambda _checked=False: self._remove_bullet(row))
        menu.addAction(action)
        menu.exec(position)

    def _remove_bullet(self, row: BulletRow) -> None:
        self.remove(row)
        self._panel.mark_dirty()


class SavedNoteCard(QFrame):
    """A saved note in the list: click to open, right-click for more."""

    def __init__(self, panel: NotesPanel, note: Note, *, current: bool) -> None:
        """Show ``note``'s title, first bullets and date."""
        super().__init__()
        self._panel = panel
        self.note = note
        palette = panel.host.colours
        border = note_border(note.colour, palette)
        self.setObjectName("savedNote")
        self.setStyleSheet(
            f"QFrame#savedNote {{ background: {palette.field};"
            f" border: {2 if current else 1}px solid {border};"
            f" border-radius: {CORNER_M}px; }}"
            f" QFrame#savedNote:hover {{ background: {palette.hover}; }}"
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_M, SPACE_S, SPACE_M, SPACE_S)
        box.setSpacing(SPACE_XS)
        heading = QLabel(note.heading)
        heading.setWordWrap(True)
        heading.setObjectName("cardTitle")
        box.addWidget(heading)
        preview = [text for text in note.bullets if text != note.heading][:2]
        if preview:
            body = QLabel("\n".join(f"• {text}" for text in preview))
            body.setWordWrap(True)
            body.setObjectName("small")
            box.addWidget(body)
        when = QLabel(short_date(note.updated.date()))
        when.setObjectName("tiny")
        box.addWidget(when)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Open the note."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._panel.open_note(self.note)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt's name
        """Offer opening or deleting the note."""
        menu = QMenu(self)
        for label, command in (
            ("Open", functools.partial(self._panel.open_note, self.note)),
            ("Delete note", functools.partial(self._panel.delete_note, self.note)),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
            if label == "Open":
                menu.addSeparator()
        menu.exec(event.globalPos())


class NotesPanel(QFrame):
    """Notes in bullet form, with saved notes listed on the right."""

    def __init__(self, host: EditorHost, parent: QWidget | None = None) -> None:
        """Build the panel with a blank note."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        palette = host.colours
        self._note_id: int | None = None
        self._dirty = False
        try:
            self._colour = NoteColour(self.book.setting(COLOUR_SETTING, NoteColour.BLUE.value))
        except ValueError:
            self._colour = NoteColour.BLUE
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_M)

        top = self._top = with_banner(self, box)
        self._box = box
        top.setSpacing(SPACE_S)
        heading = QLabel("Notes")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._status = QLabel("")
        top.addWidget(self._status)
        top.addStretch(1)
        # The buttons sit in the banner, or on their own row under it when narrow.
        self._tools = QWidget()
        tools = QHBoxLayout(self._tools)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(SPACE_S)
        tools.addStretch(1)
        self._colour_button = self._button("", self._cycle_colour, "picker")
        self._colour_button.setToolTip("Change the note's colour")
        tools.addWidget(self._colour_button)
        new = self._button("＋ New", self.new_note, "picker")
        new.setToolTip("Start a new note")
        tools.addWidget(new)
        save = self._button("Save", self.save, "primary")
        save.setToolTip("Save the note now (it also saves as you go)")
        set_kind(save, size="small")
        tools.addWidget(save)
        top.addWidget(self._tools)
        self._tools_below = False

        body = QHBoxLayout()
        body.setSpacing(SPACE_M)
        self._body = body
        self._paper = QFrame()
        self._paper.setObjectName("paper")
        paper = QVBoxLayout(self._paper)
        paper.setContentsMargins(SPACE_M, SPACE_M, SPACE_M, SPACE_M)
        paper.setSpacing(SPACE_XS)
        self._title = QLineEdit()
        self._title.setToolTip("The note's title")
        self._title.setPlaceholderText("Title (optional)")
        self._title.setStyleSheet(
            "QLineEdit { background: transparent; border: none; font-weight: 600; padding: 2px;"
            f" font-size: {TITLE_MEDIUM.size}px; }}"
        )
        self._title.textEdited.connect(lambda _text: self.mark_dirty())
        paper.addWidget(self._title)
        self.editor = NoteEditor(self)
        self._title.returnPressed.connect(self.editor.add_at_end)
        paper.addWidget(self.editor, 1)
        body.addWidget(self._paper, 3)

        self._side = QWidget()
        side = QVBoxLayout(self._side)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(4)
        label = QLabel("SAVED NOTES")
        label.setObjectName("tiny")
        side.addWidget(label)
        self._saved = QScrollArea()
        self._saved.setFrameShape(QFrame.Shape.NoFrame)
        self._saved.setWidgetResizable(True)
        self._saved.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._saved.viewport().setAutoFillBackground(False)
        side.addWidget(self._saved, 1)
        body.addWidget(self._side, 2)
        box.addLayout(body, 1)
        del palette
        self.load(None)

    def _button(self, text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Fit the saved notes to the shape: beside the note, under it, or (small) not at all.

        Wide, they sit on the right. Narrow but tall (the mini window), they go under the
        note; narrow and one row tall, there's no room, so they hide.
        """
        self._body.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self._side.setVisible(not (narrow and short))
        if narrow != self._tools_below:  # the buttons need their own row when narrow
            (self._top if narrow else self._box).removeWidget(self._tools)
            if narrow:
                self._box.insertWidget(0, self._tools)
            else:
                self._top.addWidget(self._tools)
            self._tools_below = narrow

    # ----- note life cycle -----

    def title_text(self) -> str:
        """Return the note's title as typed."""
        return self._title.text()

    @property
    def dirty(self) -> bool:
        """Return whether the note has unsaved changes."""
        return self._dirty

    def load(self, note: Note | None) -> None:
        """Show ``note`` on the paper (``None`` for a blank one)."""
        self._note_id = None if note is None else note.id
        if note is not None:
            self._colour = note.colour
        self._title.setText("" if note is None else note.title)
        bullets = () if note is None else note.bullets
        self.editor.fill(
            ((None, text) for text in bullets), "Add a bullet…" if bullets else "Jot it down…"
        )
        self._dirty = False
        self._paint()
        self.refresh_list()

    def reload(self) -> None:
        """Show the open note as it's saved now (changed in another window), or a blank one."""
        saved = {note.id: note for note in self.book.notes.all()}
        self.load(saved.get(self._note_id) if self._note_id is not None else None)

    def new_note(self) -> None:
        """Keep the current note, then start a blank one."""
        self.save_if_needed()
        self.load(None)
        self._title.setFocus()

    def save(self) -> None:
        """Save the note on the paper."""
        note = self.host.call(
            self.book.notes.save,
            self._note_id,
            self._title.text(),
            self.editor.values(),
            self._colour,
        )
        if note is not None:
            self._note_id = note.id
            self._dirty = False
            self._paint()
            self.host.say("Note saved.")

    def save_if_needed(self) -> None:
        """Quietly save unsaved changes (before switching notes or closing)."""
        if not self._dirty:
            return
        if not self._title.text().strip() and not any(t.strip() for t in self.editor.values()):
            return
        with contextlib.suppress(UserError, sqlite3.Error):
            note = self.book.notes.save(
                self._note_id, self._title.text(), self.editor.values(), self._colour
            )
            self._note_id = note.id
            self._dirty = False

    def open_note(self, note: Note) -> None:
        """Show a saved note (saving the current one first)."""
        if note.id == self._note_id:
            return
        self.save_if_needed()
        self.load(note)

    def delete_note(self, note: Note) -> None:
        """Delete a saved note after asking."""
        answer = QMessageBox.question(
            self.host.dialog_parent(), "Delete note", f"Delete “{note.heading}”?"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if (
            self.host.call(self.book.notes.delete, note.id) is not None
            and note.id == self._note_id
        ):
            self.load(None)

    def mark_dirty(self) -> None:
        """Note that there are unsaved changes."""
        if not self._dirty:
            self._dirty = True
            self._paint()

    def _cycle_colour(self) -> None:
        self._colour = self._colour.next()
        self.host.call(self.book.set_setting, COLOUR_SETTING, self._colour.value)
        self.mark_dirty()
        self._paint()

    def _paint(self) -> None:
        palette = self.host.colours
        if self._dirty:
            text, colour = "Unsaved changes", palette.amber
        elif self._note_id is None:
            text, colour = "New note", palette.muted
        else:
            text, colour = "Saved", palette.green
        self._status.setText(text)
        self._status.setStyleSheet(f"color: {colour}; font-size: 9pt;")
        border = note_border(self._colour, palette)
        self._paper.setStyleSheet(
            f"QFrame#paper {{ background: {palette.field}; border: 2px solid {border};"
            f" border-radius: 12px; }}"
        )
        self._colour_button.setText(f"{self._colour.label}  ▸")
        self._colour_button.setIcon(dot_icon(border))

    # ----- saved list -----

    def refresh_list(self) -> None:
        """Redraw the saved notes on the right."""
        holder = QWidget()
        holder.setObjectName("galleryInner")
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 4, 0)
        column.setSpacing(SPACE_S)
        notes = self.book.notes.all()
        if not notes:
            empty = QLabel("Saved notes appear here.")
            empty.setObjectName("small")
            empty.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            column.addWidget(empty)
        for note in notes:
            column.addWidget(SavedNoteCard(self, note, current=note.id == self._note_id))
        column.addStretch(1)
        old = self._saved.takeWidget()
        self._saved.setWidget(holder)
        if old is not None:
            old.deleteLater()

    def saved_cards(self) -> list[SavedNoteCard]:
        """Return the saved-note cards showing now."""
        holder = self._saved.widget()
        return [] if holder is None else holder.findChildren(SavedNoteCard)
