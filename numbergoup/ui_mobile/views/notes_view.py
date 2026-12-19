"""The Notes screen (Write tab): every note as a card, and one note open to write in.

As the desktop's notes: a note is a title and bullets, with a coloured border. The
cards come most recently changed first, two to a row; a tap opens one. Open, the title
and each bullet are boxes to type in (an emptied bullet goes when it's saved), the box
at the foot adds a bullet, and the colours are chips. **Save** keeps it; going back to
the cards keeps what was typed too, as the desktop does on switching notes.
"""

from __future__ import annotations

import flet as ft

from numbergoup.design import (
    BODY_MEDIUM,
    CORNER_M,
    LABEL_SMALL,
    SPACE_L,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
    TITLE_SMALL,
)
from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import Note, NoteColour
from numbergoup.domain.outline import bullet_line, tidy_levels
from numbergoup.domain.text import short_date
from numbergoup.palette import note_colour
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.steady_rows import SteadyRows

NO_NOTES = "No notes yet. A note is a title and a list: shopping, ideas, anything."
NEW_NOTE = "New note"
ALL_NOTES = "All notes"
ADD_BULLET = "Add a bullet…"
SHOWN_BULLETS = 4
"""How many of a note's bullets its card shows."""
PHONE_INDENT = "\u2002\u2002\u2002"
"""How far in each level of a bullet starts (three en spaces)."""
CARD_SHARE = 6
"""A card's share of a row's 12 columns: two to a row."""


class NotesScreen:
    """The notes; :meth:`refresh` redraws the cards, or the note open, from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on the cards."""
        self.host = host
        self.control = ft.ListView(expand=True, spacing=SPACE_S, padding=SPACE_L)
        self.rows = SteadyRows(self.control)
        self.open: Note | None = None
        """The note being written in (``None``: the cards, or a new note when ``writing``)."""
        self.writing = False
        self.colour = NoteColour.BLUE
        self.title_field = ft.TextField(
            label="Title", dense=True, capitalization=ft.TextCapitalization.SENTENCES
        )
        self.bullet_fields: list[ft.TextField] = []
        self.bullet_levels: list[int] = []
        """The level of each of ``bullet_fields`` (set on the computer; kept when saved)."""
        self.add_field = ft.TextField(
            hint_text=ADD_BULLET, dense=True, prefix_icon=ft.Icons.ADD,
            capitalization=ft.TextCapitalization.SENTENCES, on_submit=self._add_bullet,
        )  # fmt: skip

    def refresh(self) -> None:
        """Redraw what's showing: the cards, or the note open."""
        self.rows.show(self._note() if self.writing else self._cards())
        self.host.page.update()

    # ----- the cards -----

    def _cards(self) -> list[ft.Control]:
        notes = self.host.companion.notes()
        new = ft.FilledButton(NEW_NOTE, icon=ft.Icons.ADD, on_click=lambda _e: self.start(None))
        if not notes:
            return [new, ft.Text(NO_NOTES, color=self.host.colours.muted)]
        grid = ft.ResponsiveRow(
            [self._card(note) for note in notes], spacing=SPACE_S, run_spacing=SPACE_S
        )
        return [new, grid]

    def _card(self, note: Note) -> ft.Control:
        colours = self.host.colours
        lines: list[ft.Control] = [
            ft.Text(
                note.heading,
                size=TITLE_SMALL.size,
                weight=ft.FontWeight.W_600,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
        ]
        rest = note.body()
        shown = rest[:SHOWN_BULLETS]
        lines += [
            ft.Text(
                bullet_line(level, text, PHONE_INDENT),
                size=BODY_MEDIUM.size,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
            for level, text in shown
        ]
        hidden = len(rest) - len(shown)
        if hidden > 0:
            lines.append(ft.Text(f"+{hidden} more", size=LABEL_SMALL.size, color=colours.muted))
        lines.append(
            ft.Text(short_date(note.updated.date()), size=LABEL_SMALL.size, color=colours.muted)
        )
        return ft.Container(
            ft.Column(lines, spacing=SPACE_XS),
            col=CARD_SHARE,
            padding=SPACE_M,
            border_radius=CORNER_M,
            bgcolor=colours.surface,
            border=ft.Border.all(2, note_colour(note.colour, colours)),
            on_click=lambda _e: self.start(note),
            tooltip=f"Open “{note.heading}”",
        )

    # ----- one note -----

    def start(self, note: Note | None) -> None:
        """Open ``note`` to write in (``None``: a new one)."""
        self.open = note
        self.writing = True
        self.colour = note.colour if note else self.colour
        self.title_field.value = note.title if note else ""
        outline = note.outline() if note else ()
        self.bullet_fields = [self._bullet_field(level, text) for level, text in outline]
        self.bullet_levels = [level for level, _ in outline]
        self.add_field.value = ""
        self.refresh()

    def _bullet_field(self, level: int, text: str) -> ft.TextField:
        return ft.TextField(
            value=text, dense=True, multiline=True,
            capitalization=ft.TextCapitalization.SENTENCES,
            prefix=ft.Text(bullet_line(level, "", PHONE_INDENT)),
        )  # fmt: skip

    def _note(self) -> list[ft.Control]:
        colours = self.host.colours
        top = ft.Row(
            [
                ft.TextButton(f"‹ {ALL_NOTES}", on_click=lambda _e: self.back()),
                ft.Container(expand=True),
                ft.IconButton(
                    ft.Icons.DELETE_OUTLINE,
                    tooltip="Delete the note",
                    on_click=lambda _e: self.ask_delete(),
                    visible=self.open is not None,
                ),
                ft.FilledButton("Save", icon=ft.Icons.CHECK, on_click=lambda _e: self.save()),
            ]
        )
        chips = ft.Row(
            [
                ft.Container(
                    width=SPACE_L * 2,
                    height=SPACE_L * 2,
                    border_radius=CORNER_M,
                    bgcolor=note_colour(colour, colours),
                    border=ft.Border.all(2, colours.text) if colour is self.colour else None,
                    on_click=lambda _e, c=colour: self.choose(c),
                    tooltip=colour.label,
                )
                for colour in NoteColour
            ],
            spacing=SPACE_S,
        )
        return [top, self.title_field, *self.bullet_fields, self.add_field, chips]

    def choose(self, colour: NoteColour) -> None:
        """Give the note open ``colour``."""
        self.colour = colour
        self.refresh()

    def _add_bullet(self, _event: object = None) -> None:
        text = (self.add_field.value or "").strip()
        if text:
            self.bullet_fields.append(self._bullet_field(0, text))
            self.bullet_levels.append(0)
            self.add_field.value = ""
        self.refresh()

    def _typed(self) -> tuple[str, list[str], list[int]]:
        """Return the title, the bullets and their levels as typed (the one being added last)."""
        bullets = [field.value or "" for field in self.bullet_fields]
        pending = (self.add_field.value or "").strip()
        title = self.title_field.value or ""
        if pending:
            return title, [*bullets, pending], [*self.bullet_levels, 0]
        return title, bullets, list(self.bullet_levels)

    def _changed(self) -> bool:
        """Whether anything typed differs from the note as it's saved (or a new one is blank)."""
        title, bullets, levels = self._typed()
        typed = zip(levels, bullets, strict=True)
        kept = [(level, " ".join(text.split())) for level, text in typed if text.strip()]
        if self.open is None:
            return bool(title.strip() or kept)
        texts = tuple(text for _, text in kept)
        return (
            " ".join(title.split()) != self.open.title
            or texts != self.open.bullets
            or tidy_levels(level for level, _ in kept) != self.open.levels
            or self.colour is not self.open.colour
        )

    def save(self) -> bool:
        """Save the note open, and stay on it; return whether it saved."""
        title, bullets, levels = self._typed()
        saved: list[Note] = []
        note_id = self.open.id if self.open else None
        if not self.host.attempt(
            lambda: saved.append(
                self.host.companion.save_note(note_id, title, bullets, self.colour, levels)
            )
        ):
            return False
        self.start(saved[0])
        return True

    def back(self) -> None:
        """Go back to the cards, keeping what was typed (quietly, as the desktop does)."""
        if self._changed():
            title, bullets, levels = self._typed()
            note_id = self.open.id if self.open else None
            try:
                self.host.companion.save_note(note_id, title, bullets, self.colour, levels)
            except UserError as error:
                self.host.toast(str(error), error=True)
                return
        self.writing = False
        self.open = None
        self.refresh()

    def ask_delete(self) -> None:
        """Ask before deleting the note open, then delete it."""
        note = self.open
        if note is None:
            return
        page = self.host.page

        def answered(delete: bool) -> None:
            page.pop_dialog()
            if delete and self.host.attempt(lambda: self.host.companion.delete_note(note.id)):
                self.writing = False
                self.open = None
            self.refresh()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Delete the note?"),
                content=ft.Text(f"“{note.heading}” goes for good, on every linked device."),
                actions=[
                    ft.TextButton("Keep it", on_click=lambda _e: answered(False)),
                    ft.FilledButton("Delete", on_click=lambda _e: answered(True)),
                ],
            )
        )
