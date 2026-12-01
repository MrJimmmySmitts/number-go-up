"""The notes panel: the note being edited and the saved notes beside it."""

from __future__ import annotations

import contextlib
import functools
import sqlite3
import tkinter as tk
from tkinter import messagebox
from typing import Any, TYPE_CHECKING

from numbergoup.domain.errors import UserError
from numbergoup.domain.notes import Note, NoteColour
from numbergoup.domain.text import short_date
from numbergoup.palette import LIGHT, Palette
from numbergoup.ui.theme import with_descendants, wrap_to_width
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.field import Field
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.scroll_list import ScrollList
from numbergoup.ui.editors.bullet_editor import BulletEditor, BulletRow

if TYPE_CHECKING:
    from numbergoup.ui.host import EditorHost


def note_border(colour: NoteColour, palette: Palette) -> str:
    """Return the border colour of a note (the paper itself is a neutral highlight)."""
    return {
        NoteColour.BLUE: palette.primary,
        NoteColour.GREEN: palette.green,
        NoteColour.PINK: "#DB2777" if palette is LIGHT else "#F472B6",
        NoteColour.PURPLE: palette.purple,
    }[colour]


class NotesPanel(BulletEditor):
    """Post-it notes in bullet form, with saved notes listed on the right."""

    def __init__(self, app: EditorHost, card: tk.Frame) -> None:
        """Build the panel inside ``card``."""
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        self._note_id: int | None = None
        self._colour = NoteColour(app.book.setting("notes.colour", NoteColour.BLUE.value))
        self._dirty = False

        card.columnconfigure(0, weight=3, uniform="notes")
        card.columnconfigure(1, weight=2, uniform="notes")
        card.rowconfigure(1, weight=1)
        top = tk.Frame(card, bg=surface)
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, px(8)))
        tk.Label(top, text="Notes", font=fonts.heading, bg=surface, fg=palette.text).pack(
            side="left"
        )
        self._status = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._status.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        Chip(
            top, theme, "Save", bg=surface, fill=palette.primary, fg=palette.on_primary,
            hover_fill=palette.primary_hover, font=fonts.small_bold, command=self.save,
            padx=14, pady=5, radius=10,
        ).pack(side="right")  # fmt: skip
        ghost: dict[str, Any] = {
            "bg": surface, "fill": surface, "fg": palette.text, "outline": palette.border,
            "hover_fill": palette.hover, "font": fonts.small_bold, "padx": 10, "pady": 5,
            "radius": 10,
        }  # fmt: skip
        Chip(top, theme, "＋ New", command=self.new_note, **ghost).pack(
            side="right", padx=(0, px(6))
        )
        self._colour_chip = Chip(top, theme, "", command=self._cycle_colour, **ghost)
        self._colour_chip.pack(side="right", padx=(0, px(6)))

        paper = palette.field
        self._paper = Panel(
            card, theme, bg=surface, fill=paper, outline=note_border(self._colour, palette),
            outline_width=2, radius=12, padx=12, pady=10,
        )  # fmt: skip
        self._paper.grid(row=1, column=0, sticky="nsew", padx=(0, px(10)))
        self._title = Field(
            self._paper.inner, theme, "Title (optional)", bg=paper, fill=paper, outline=paper,
            font=fonts.body_bold,
        )  # fmt: skip
        self._title.pack(fill="x")
        self._title.entry.bind("<KeyRelease>", lambda _event: self._mark_dirty(), add="+")
        listing = ScrollList(self._paper.inner, paper)
        listing.pack(fill="both", expand=True, pady=(px(4), 0))
        super().__init__(app, listing, paper)
        self._title.on_return(self.add_at_end)

        side = tk.Frame(card, bg=surface)
        side.grid(row=1, column=1, sticky="nsew")
        tk.Label(
            side, text="SAVED NOTES", font=fonts.tiny_bold, bg=surface, fg=palette.faint,
            anchor="w",
        ).pack(fill="x")  # fmt: skip
        self._saved = ScrollList(side, surface)
        self._saved.pack(fill="both", expand=True, pady=(px(4), 0))
        self.load(None)

    # ----- note life cycle -----

    def load(self, note: Note | None) -> None:
        """Show ``note`` on the paper (``None`` for a blank one)."""
        self._note_id = None if note is None else note.id
        if note is not None:
            self._colour = note.colour
        self._recolour_paper()
        if note is None or not note.title:
            self._title.clear()
        else:
            self._title.set_value(note.title)
        bullets = () if note is None else note.bullets
        self.fill(
            ((None, text) for text in bullets), "Add a bullet…" if bullets else "Jot it down…"
        )
        self._dirty = False
        self._paint_status()
        self.refresh_list()

    def new_note(self) -> None:
        """Keep the current note, then start a blank one."""
        self.save_if_needed()
        self.load(None)
        self._title.focus_set()

    def save(self) -> None:
        """Save the note on the paper."""
        note = self.app.call(
            self.book.notes.save, self._note_id, self._title.value(), self.values(), self._colour
        )
        if note is not None:
            self._note_id = note.id
            self._dirty = False
            self._paint_status()
            self.app.say("Note saved.")

    def save_if_needed(self) -> None:
        """Quietly save unsaved changes (used before switching notes or closing)."""
        if not self._dirty:
            return
        if not self._title.value().strip() and not any(text.strip() for text in self.values()):
            return
        with contextlib.suppress(UserError, sqlite3.Error):
            note = self.book.notes.save(
                self._note_id, self._title.value(), self.values(), self._colour
            )
            self._note_id = note.id
            self._dirty = False

    def _open(self, note: Note) -> None:
        if note.id == self._note_id:
            return
        self.save_if_needed()
        self.load(note)

    def _delete(self, note: Note) -> None:
        if not messagebox.askyesno(
            "Delete note", f"Delete “{note.heading}”?", parent=self.app.root
        ):
            return
        if self.app.call(self.book.notes.delete, note.id) is not None and note.id == self._note_id:
            self.load(None)

    # ----- editing hooks -----

    def edited(self, row: BulletRow) -> None:
        """Typing makes the note unsaved."""
        if row.value() != row.saved_text:
            self._mark_dirty()

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Notes save as a whole; leaving an empty bullet removes it."""
        if (
            finishing
            and row.alive
            and row in self.rows
            and not row.value().strip()
            and (len(self.rows) > 1 or self._title.value().strip())
        ):
            self.remove(row)
        if row.alive and row.value() != row.saved_text:
            row.saved_text = row.value()
            self._mark_dirty()

    def discard(self, row: BulletRow) -> None:
        """Removing a bullet makes the note unsaved."""
        del row  # the note is saved as a whole, so which bullet doesn't matter
        self._mark_dirty()

    def row_menu(self, event: tk.Event[Any], row: BulletRow) -> None:
        """Offer deleting the bullet."""
        menu = self.app.menu()
        menu.add_command(label="Delete bullet", command=lambda: self._remove_bullet(row))
        self.app.popup(menu, event.x_root, event.y_root)

    def _remove_bullet(self, row: BulletRow) -> None:
        self.remove(row)
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        if not self._dirty:
            self._dirty = True
            self._paint_status()

    def _paint_status(self) -> None:
        palette = self.theme.palette
        if self._dirty:
            self._status.configure(text="Unsaved changes", fg=palette.amber)
        elif self._note_id is None:
            self._status.configure(text="New note", fg=palette.faint)
        else:
            self._status.configure(text="Saved", fg=palette.green)
        self._colour_chip.update_style(
            text=f"{self._colour.label}  ▸", dot=note_border(self._colour, palette)
        )

    def _cycle_colour(self) -> None:
        self._colour = self._colour.next()
        self.app.call(self.book.set_setting, "notes.colour", self._colour.value)
        self._recolour_paper()
        self._mark_dirty()
        self._paint_status()

    def _recolour_paper(self) -> None:
        self._paper.set_outline(note_border(self._colour, self.theme.palette))

    # ----- saved list -----

    def refresh_list(self) -> None:
        """Redraw the saved notes on the right."""
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px
        surface = palette.surface
        listing = self._saved
        listing.clear()
        notes = self.book.notes.all()
        if not notes:
            tk.Label(
                listing.inner, text="Saved notes appear here.", font=fonts.small, bg=surface,
                fg=palette.faint,
            ).pack(pady=px(16))  # fmt: skip
        for note in notes:
            paper = palette.field
            current = note.id == self._note_id
            card = Panel(
                listing.inner, self.theme, bg=surface, fill=paper,
                outline=note_border(note.colour, palette), outline_width=2 if current else 1,
                radius=10, padx=10, pady=7, fit="y",
            )  # fmt: skip
            card.pack(fill="x", pady=(0, px(6)))
            heading = tk.Label(
                card.inner, text=note.heading, font=fonts.small_bold, bg=paper, fg=palette.text,
                anchor="w", justify="left",
            )  # fmt: skip
            heading.pack(fill="x")
            wrap_to_width(heading)
            preview = [text for text in note.bullets if text != note.heading][:2]
            if preview:
                lines = "\n".join(f"• {text}" for text in preview)
                body = tk.Label(
                    card.inner, text=lines, font=fonts.small, bg=paper, fg=palette.muted,
                    anchor="w", justify="left",
                )  # fmt: skip
                body.pack(fill="x")
                wrap_to_width(body)
            tk.Label(
                card.inner, text=short_date(note.updated.date()), font=fonts.tiny_bold, bg=paper,
                fg=palette.muted, anchor="w",
            ).pack(fill="x")  # fmt: skip
            for widget in with_descendants(card):
                widget["cursor"] = "hand2"
                widget.bind("<Button-1>", functools.partial(self._open_clicked, note))
                widget.bind("<Button-3>", functools.partial(self._note_menu, note))

    def _open_clicked(self, note: Note, _event: tk.Event[Any]) -> None:
        self._open(note)

    def _note_menu(self, note: Note, event: tk.Event[Any]) -> None:
        menu = self.app.menu()
        menu.add_command(label="Open", command=lambda: self._open(note))
        menu.add_separator()
        menu.add_command(label="Delete note", command=lambda: self._delete(note))
        self.app.popup(menu, event.x_root, event.y_root)
