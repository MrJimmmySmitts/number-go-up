"""UI editors: the bullet journal and notes panels."""

from __future__ import annotations

import contextlib
import functools
import sqlite3
import tkinter as tk
from collections.abc import Iterable
from datetime import date, timedelta
from tkinter import messagebox
from typing import Any, TYPE_CHECKING

from numbergoup.domain import Note, NoteColour, UserError, long_date, short_date
from numbergoup.ui.theme import (
    LIGHT,
    Palette,
    Theme,
    mix,
    rarity_colour,
    tint,
    with_descendants,
    wrap_to_width,
)
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.date_picker import DatePicker
from numbergoup.ui.widgets.field import Field
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.scroll_list import ScrollList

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


class BulletRow:
    """One editable bullet: a dot and a text box that grows as it wraps."""

    def __init__(
        self, theme: Theme, parent: tk.Misc, entry_id: int | None, text: str, *, bg: str
    ) -> None:
        """Create the row's widgets (not yet packed)."""
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.entry_id = entry_id
        self.saved_text = text
        self.save_job: str | None = None
        self.frame = tk.Frame(parent, bg=bg)
        self.dot = tk.Label(
            self.frame, text="•", font=fonts.bullet, width=2, bg=bg, fg=palette.primary
        )
        self.dot.pack(side="left", anchor="n")
        self.text = tk.Text(
            self.frame,
            font=fonts.body,
            height=1,
            wrap="word",
            bd=0,
            relief="flat",
            highlightthickness=0,
            padx=0,
            pady=px(3),
            bg=bg,
            fg=palette.text,
            insertbackground=palette.text,
            selectbackground=palette.primary_soft,
            selectforeground=palette.text,
            undo=True,
        )
        self.text.pack(side="left", fill="x", expand=True)
        self.text.insert("1.0", text)
        self.text.edit_reset()
        self.text.bind("<Configure>", lambda _event: self.fit())

    @property
    def alive(self) -> bool:
        """Return whether the widgets still exist."""
        try:
            return bool(self.frame.winfo_exists())
        except tk.TclError:
            return False

    def value(self) -> str:
        """Return the text as typed."""
        return self.text.get("1.0", "end-1c")

    def set_value(self, text: str) -> None:
        """Replace the text."""
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.fit()

    def fit(self) -> None:
        """Make the box exactly as tall as its wrapped text."""
        if not self.alive:
            return
        result = self.text.count("1.0", "end-1c", "displaylines")
        lines = (result[0] if isinstance(result, tuple) else result) or 0
        height = int(lines) + 1
        if int(self.text.cget("height")) != height:
            self.text.configure(height=height)

    def focus(self, index: str = "end-1c") -> None:
        """Put the cursor at ``index``."""
        self.text.focus_set()
        self.text.mark_set("insert", index)
        self.text.see("insert")


class BulletEditor:
    """A column of bullets: Enter splits, Backspace joins, arrows move between them.

    Subclasses decide what saving means by overriding :meth:`commit`,
    :meth:`discard` and :meth:`edited`.
    """

    def __init__(self, app: EditorHost, listing: ScrollList, bg: str) -> None:
        """Edit bullets shown inside ``listing``."""
        self.app = app
        self.book = app.book
        self.theme = app.theme
        self.rows: list[BulletRow] = []
        self._listing = listing
        self._bg = bg
        self._adder: tk.Frame | None = None
        self._adder_label: tk.Label | None = None
        listing.on_background_click(self.add_at_end)

    # ----- hooks -----

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Save ``row``; ``finishing`` means the user has left it."""

    def discard(self, row: BulletRow) -> None:
        """Forget a row the user has removed."""

    def edited(self, row: BulletRow) -> None:
        """React to typing in ``row``."""

    def row_menu(self, event: tk.Event[Any], row: BulletRow) -> None:
        """Show a right-click menu for ``row``."""

    # ----- building -----

    def fill(self, rows: Iterable[tuple[int | None, str]], adder_text: str) -> None:
        """Replace every row, then add the faint 'add a bullet' line."""
        palette, fonts = self.theme.palette, self.theme.fonts
        self.rows = []
        self._listing.clear()
        for entry_id, text in rows:
            self._make_row(entry_id, text).frame.pack(fill="x")
        self._adder = tk.Frame(self._listing.inner, bg=self._bg, cursor="xterm")
        self._adder.pack(fill="x")
        tk.Label(
            self._adder, text="•", font=fonts.bullet, width=2, bg=self._bg, fg=palette.faint
        ).pack(side="left", anchor="n")
        self._adder_label = tk.Label(
            self._adder,
            text=adder_text,
            font=fonts.body,
            bg=self._bg,
            fg=palette.faint,
            anchor="w",
        )
        self._adder_label.pack(side="left", fill="x", expand=True, pady=self.theme.px(3))
        for widget in with_descendants(self._adder):
            widget.bind("<Button-1>", lambda _event: self.add_at_end())

    def values(self) -> list[str]:
        """Return every row's text, in order."""
        return [row.value() for row in self.rows if row.alive]

    def _make_row(self, entry_id: int | None, text: str) -> BulletRow:
        row = BulletRow(self.theme, self._listing.inner, entry_id, text, bg=self._bg)
        widget = row.text
        widget.bind("<Return>", lambda _event: self._on_return(row))
        widget.bind("<KP_Enter>", lambda _event: self._on_return(row))
        widget.bind("<BackSpace>", lambda _event: self._on_backspace(row))
        widget.bind("<Up>", lambda _event: self._on_up(row))
        widget.bind("<Down>", lambda _event: self._on_down(row))
        widget.bind("<KeyRelease>", lambda _event: self._on_key_release(row))
        widget.bind("<FocusOut>", lambda _event: self.commit(row, finishing=True))
        for item in (row.frame, row.dot, row.text):
            item.bind("<Button-3>", lambda event: self.row_menu(event, row))
        self.rows.append(row)
        return row

    def insert_after(self, anchor: BulletRow | None, text: str = "") -> BulletRow:
        """Create a row straight after ``anchor`` (or at the end)."""
        row = self._make_row(None, text)
        self.rows.remove(row)
        if anchor is None:
            self.rows.append(row)
            if self._adder is not None:
                row.frame.pack(fill="x", before=self._adder)
            else:
                row.frame.pack(fill="x")
        else:
            self.rows.insert(self.rows.index(anchor) + 1, row)
            row.frame.pack(fill="x", after=anchor.frame)
        if self._adder_label is not None:
            self._adder_label.configure(text="Add a bullet…")
        row.text.after_idle(row.fit)
        return row

    def add_at_end(self) -> None:
        """Start a new bullet at the bottom (or reuse an empty one there)."""
        if self.rows and not self.rows[-1].value().strip():
            target = self.rows[-1]
        else:
            target = self.insert_after(None)
        target.focus()
        self.app.root.after_idle(lambda: self._listing.see(target.frame))

    def remove(self, row: BulletRow) -> None:
        """Take a row off screen."""
        if row in self.rows:
            self.rows.remove(row)
        if row.save_job is not None:
            with contextlib.suppress(tk.TclError):
                row.text.after_cancel(row.save_job)
            row.save_job = None
        if row.alive:
            row.frame.destroy()

    # ----- keys -----

    def _on_key_release(self, row: BulletRow) -> None:
        row.fit()
        self.edited(row)

    def _on_return(self, row: BulletRow) -> str:
        before = row.text.get("1.0", "insert")
        after = row.text.get("insert", "end-1c")
        if not before.strip() and not after.strip():
            return "break"
        row.set_value(before.rstrip())
        self.commit(row)
        new_row = self.insert_after(row, after.lstrip())
        if after.strip():
            self.commit(new_row)
        new_row.focus("1.0")
        self.app.root.after_idle(lambda: self._listing.see(new_row.frame))
        return "break"

    def _on_backspace(self, row: BulletRow) -> str | None:
        if row.text.tag_ranges("sel") or row.text.compare("insert", "!=", "1.0"):
            return None
        index = self.rows.index(row)
        if index == 0:
            return "break"
        previous = self.rows[index - 1]
        join_at = len(previous.value())
        if row.value():
            previous.text.insert("end-1c", (" " if previous.value() else "") + row.value())
            self.commit(previous)
        self.discard(row)
        self.remove(row)
        previous.fit()
        previous.focus(f"1.0+{join_at}c")
        return "break"

    def _on_up(self, row: BulletRow) -> str | None:
        index = self.rows.index(row)
        if row.text.compare("insert display linestart", "==", "1.0") and index > 0:
            self.rows[index - 1].focus()
            return "break"
        return None

    def _on_down(self, row: BulletRow) -> str | None:
        index = self.rows.index(row)
        if (
            row.text.compare("insert display lineend", ">=", "end-1c")
            and index < len(self.rows) - 1
        ):
            self.rows[index + 1].focus("1.0")
            return "break"
        return None


class JournalPanel(BulletEditor):
    """The journal: a date's bullets, saved as you type, scored as an automatic task."""

    def __init__(self, app: EditorHost, card: tk.Frame, day: date) -> None:
        """Build the panel inside ``card`` showing ``day``."""
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        top = tk.Frame(card, bg=surface)
        top.pack(fill="x", pady=(0, px(8)))
        tk.Label(top, text="Bullet journal", font=fonts.heading, bg=surface, fg=palette.text).pack(
            side="left"
        )
        self._count = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._count.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        self.tier_chip = Chip(
            top, theme, "", bg=surface, fill=palette.track, fg=palette.faint,
            font=fonts.tiny_bold, padx=8, pady=3,
        )  # fmt: skip
        self.tier_chip.pack(side="right")
        self._next_tier = tk.Label(top, font=fonts.small, bg=surface, fg=palette.muted)
        self._next_tier.pack(side="right", padx=(0, px(8)))

        nav = Panel(
            card, theme, bg=surface, fill=palette.field, outline=palette.border,
            radius=12, padx=4, pady=3, fit="y",
        )  # fmt: skip
        nav.pack(fill="x")
        arrows: dict[str, Any] = {
            "bg": palette.field, "fill": palette.field, "fg": palette.muted,
            "hover_fill": palette.hover, "font": fonts.date, "padx": 12, "pady": 2, "radius": 8,
        }  # fmt: skip
        Chip(nav.inner, theme, "‹", command=lambda: self.go(-1), **arrows).pack(side="left")
        Chip(nav.inner, theme, "›", command=lambda: self.go(1), **arrows).pack(side="right")
        self._today_chip = Chip(
            nav.inner, theme, "Today", bg=palette.field, fill=palette.primary_soft,
            fg=palette.primary, font=fonts.small_bold, command=self.go_today,
            padx=10, pady=4, radius=8,
        )  # fmt: skip
        self._today_chip.pack(side="right", padx=(0, px(4)))
        self._date_chip = Chip(
            nav.inner, theme, "", bg=palette.field, fill=palette.field, fg=palette.text,
            hover_fill=palette.hover, font=fonts.date, command=self._pick_day,
            padx=12, pady=2, radius=8,
        )  # fmt: skip
        self._date_chip.pack(side="left", expand=True)

        tk.Label(
            card,
            text="Enter adds a bullet  ·  Click the date for the calendar  ·  Right-click for more",
            font=fonts.small,
            bg=surface,
            fg=palette.faint,
        ).pack(side="bottom", fill="x", pady=(px(6), 0))
        listing = ScrollList(card, surface)
        listing.pack(fill="both", expand=True, pady=(px(8), 0))
        super().__init__(app, listing, surface)
        self.day = day
        self.render()

    # ----- showing a day -----

    def render(self) -> None:
        """Show the current day's bullets."""
        entries = self.book.journal.entries_on(self.day)
        self.fill(
            ((entry.id, entry.text) for entry in entries),
            "Add a bullet…" if entries else "Start writing…",
        )
        palette = self.theme.palette
        self._date_chip.update_style(text=long_date(self.day))
        on_today = self.day == self.book.today()
        self._today_chip.update_style(
            fill=palette.track if on_today else palette.primary_soft,
            fg=palette.faint if on_today else palette.primary,
            hover_fill=None if on_today else mix(palette.primary_soft, palette.primary, 0.12),
        )
        self.update_count()

    def update_count(self) -> None:
        """Refresh the bullet count and the day's tier."""
        saved = sum(1 for row in self.rows if row.entry_id is not None)
        self._count.configure(text=f"{saved} bullet{'' if saved == 1 else 's'}")
        palette = self.theme.palette
        state = self.book.journal.state(self.day)
        if state.tier is None:
            self.tier_chip.update_style(
                text="Write to log the journal", fill=palette.track, fg=palette.faint
            )
        else:
            colour = rarity_colour(state.tier, palette)
            self.tier_chip.update_style(
                text=f"◆ {state.tier.label.upper()}  ·  WIS +{state.reward}",
                fill=tint(colour, palette),
                fg=colour,
            )
        upcoming = state.next_tier
        if upcoming is None:
            self._next_tier.configure(text="Top tier!")
        else:
            needed, rarity = upcoming
            more = needed - state.bullets
            self._next_tier.configure(
                text=f"{more} more for {rarity.label}",
                fg=rarity_colour(rarity, palette),
            )

    def show_day(self, day: date) -> None:
        """Save any edits, then switch to ``day``."""
        self.flush()
        self.day = day
        self.render()

    def go(self, days: int) -> None:
        """Move forward or back by ``days``."""
        self.show_day(self.day + timedelta(days=days))

    def go_today(self) -> None:
        """Show today."""
        self.show_day(self.book.today())

    def _highlights(self) -> dict[date, str]:
        palette = self.theme.palette
        return {
            day: rarity_colour(tier, palette) for day, tier in self.book.journal.tiers().items()
        }

    def _pick_day(self) -> None:
        def jump(day: date | None) -> None:
            if day is not None:
                self.show_day(day)

        DatePicker(
            self._date_chip,
            self.theme,
            selected=self.day,
            today=self.book.today(),
            on_pick=jump,
            allow_clear=False,
            title="SHADED DAYS HAVE ENTRIES",
            highlights=self._highlights(),
        )

    # ----- saving -----

    def edited(self, row: BulletRow) -> None:
        """Save a moment after typing stops."""
        if row.save_job is not None:
            row.text.after_cancel(row.save_job)
        row.save_job = row.text.after(700, lambda: self.commit(row))

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Write a row to the database, removing it if it was left empty."""
        if row.save_job is not None:
            with contextlib.suppress(tk.TclError):
                row.text.after_cancel(row.save_job)
            row.save_job = None
        if not row.alive or row not in self.rows:
            return
        text = " ".join(row.value().split())
        if not text:
            if finishing:
                self.discard(row)
                self.remove(row)
                self.update_count()
            return
        if row.entry_id is None:
            entry = self.app.call(
                self.book.journal.add, self.day, text, self._previous_saved_id(row)
            )
            if entry is not None:
                row.entry_id = entry.id
                row.saved_text = text
                self.update_count()
        elif text != row.saved_text:
            if self.app.call(self.book.journal.update, row.entry_id, text) is not None:
                row.saved_text = text

    def discard(self, row: BulletRow) -> None:
        """Delete a removed bullet from the database."""
        if row.entry_id is not None:
            self.app.call(self.book.journal.delete, row.entry_id)
            row.entry_id = None
        self.update_count()

    def flush(self) -> None:
        """Save every row now, dropping empty ones."""
        for row in list(self.rows):
            self.commit(row, finishing=True)

    def _previous_saved_id(self, row: BulletRow) -> int | None:
        for earlier in reversed(self.rows[: self.rows.index(row)]):
            if earlier.entry_id is not None:
                return earlier.entry_id
        return None

    # ----- menu -----

    def row_menu(self, event: tk.Event[Any], row: BulletRow) -> None:
        """Offer turning a bullet into a task, moving it, or deleting it."""
        self.commit(row)
        menu = self.app.menu()
        if row.entry_id is not None:
            entry_id = row.entry_id
            menu.add_command(
                label="Add to the task catalogue",
                command=lambda: self._copy_to_tasks(entry_id),
            )
            menu.add_command(label="Move to another day…", command=lambda: self._move(row))
            menu.add_separator()
        menu.add_command(label="Delete bullet", command=lambda: self._delete(row))
        self.app.popup(menu, event.x_root, event.y_root)

    def _copy_to_tasks(self, entry_id: int) -> None:
        task = self.app.call(self.book.tasks.copy_from_journal, entry_id)
        if task is not None:
            self.app.say(f"Added “{task.title}” to {task.category.label} and Daily tasks.")

    def _move(self, row: BulletRow) -> None:
        def move(day: date | None) -> None:
            if day is None or row.entry_id is None:
                return
            if self.app.call(self.book.journal.move, row.entry_id, day) is not None:
                self.remove(row)
                self.update_count()
                self.app.say(f"Moved to {long_date(day)}.")

        DatePicker(
            row.frame,
            self.theme,
            selected=None,
            today=self.book.today(),
            on_pick=move,
            allow_clear=False,
            title="MOVE TO",
            highlights=self._highlights(),
        )

    def _delete(self, row: BulletRow) -> None:
        self.discard(row)
        self.remove(row)
        self.update_count()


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
