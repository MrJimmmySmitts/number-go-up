"""An editable list of bullets, shared by the journal and notes."""

from __future__ import annotations

import contextlib
import tkinter as tk
from collections.abc import Iterable
from typing import Any, TYPE_CHECKING

from numbergoup.ui.theme import Theme, with_descendants
from numbergoup.ui.widgets.scroll_list import ScrollList

if TYPE_CHECKING:
    from numbergoup.ui.host import EditorHost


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
