"""UI: the profile picker and login, shown in the main window before a profile opens."""

from __future__ import annotations

import functools
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox
from typing import Any

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.profiles import (
    MAX_PASSWORD_LENGTH,
    MAX_PROFILE_NAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    Profile,
    ProfileStore,
)
from numbergoup.storage.database import Database
from numbergoup.ui import tk_safety
from numbergoup.palette import LIGHT, mix
from numbergoup.ui.theme import Theme, screen_work_area
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.field import Field
from numbergoup.ui.widgets.panel import Panel

CARD_WIDTH = 380


class LoginScreen:
    """Pick a profile and unlock it, or make one. Hands the opened database to ``on_open``."""

    def __init__(
        self,
        root: tk.Tk,
        store: ProfileStore,
        on_open: Callable[[Database], None],
        *,
        import_from: Path | None = None,
    ) -> None:
        """Show the picker (or, with no profiles yet, the first-profile form) in ``root``.

        ``import_from`` is an unencrypted database that the first profile takes over.
        """
        tk_safety.install()  # widgets cancel their pending after() jobs when destroyed
        self.root = root
        self.store = store
        self._on_open = on_open
        self._import_from = import_from
        self.theme = Theme(root, LIGHT)
        self._page_frame: tk.Frame | None = None
        self._message: tk.Label | None = None
        self._busy = False
        root.title(APP_NAME)
        root.configure(bg=self.theme.palette.bg)
        self._size_window()
        if store.profiles():
            self.show_picker()
        else:
            self.show_create()

    # ----- pages -----

    def show_picker(self, message: str = "") -> None:
        """List the profiles to choose from."""
        body = self._page("Who's using it?", "Pick your profile to unlock it.")
        for profile in self.store.profiles():
            self._button(
                body, profile.name, functools.partial(self.show_unlock, profile), kind="choice"
            )
        self._gap(body, 6)
        self._button(body, "+ New profile", self.show_create, kind="secondary")
        self._finish(body, message)

    def show_unlock(self, profile: Profile, message: str = "", *, error: bool = False) -> None:
        """Ask for ``profile``'s password."""
        body = self._page(profile.name, "Enter your password to unlock your data.")
        password = self._field(body, "Password", secret=True)

        def unlock() -> None:
            self._run(lambda: self._open(self.store.unlock(profile.id, password.value())))

        password.on_return(unlock)
        self._button(body, "Unlock", unlock)
        links = self._links(body)
        self._link(links, "Forgot password?", lambda: self.show_recover(profile))
        self._link(links, "Change password", lambda: self.show_change_password(profile))
        self._link(links, "Delete", lambda: self.show_delete(profile), danger=True)
        self._back(body, self.show_picker)
        self._finish(body, message, error=error, focus=password)

    def show_create(self) -> None:
        """Ask for a new profile's name and password."""
        first = not self.store.profiles()
        if first and self._import_from is not None:
            note = (
                "Your existing tasks, journal and notes will move into this profile "
                "and be encrypted with its password."
            )
        else:
            note = "Everything in a profile is encrypted with its password."
        body = self._page("Create your profile" if first else "New profile", note)
        name = self._field(body, "Your name", max_length=MAX_PROFILE_NAME_LENGTH)
        password = self._field(body, f"Password ({MIN_PASSWORD_LENGTH}+ characters)", secret=True)
        confirm = self._field(body, "Password again", secret=True)

        def create() -> None:
            if password.value() != confirm.value():
                self._say("The passwords don't match.", error=True)
                return
            import_from = self._import_from if first else None

            def work() -> None:
                database, code = self.store.create(
                    name.value(), password.value(), import_from=import_from
                )
                if import_from is not None:
                    self._import_from = None
                self.show_recovery_code(database, code)

            self._run(work, "Creating your profile…")

        confirm.on_return(create)
        self._button(body, "Create profile", create)
        if not first:
            self._back(body, self.show_picker)
        self._finish(body, focus=name)

    def show_recovery_code(self, database: Database, code: str) -> None:
        """Show the one-time recovery key, then open the profile."""
        self.root.protocol("WM_DELETE_WINDOW", lambda: self._quit_with(database))
        body = self._page(
            "Save your recovery key",
            "If you forget your password, this key is the only way back into your data. "
            "Write it down or keep it in a password manager. It won't be shown again.",
        )
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px
        groups = code.split("-")
        half = len(groups) // 2
        tk.Label(
            body,
            text="-".join(groups[:half]) + "-\n" + "-".join(groups[half:]),
            font=fonts.heading,
            justify="center",
            bg=palette.primary_soft,
            fg=palette.text,
        ).pack(fill="x", ipady=px(10), pady=(0, px(10)))

        def copy() -> None:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
            self._say("Copied. Paste it somewhere safe, then clear your clipboard.")

        self._button(body, "Copy to clipboard", copy, kind="secondary")
        saved = tk.BooleanVar(master=self.root, value=False)
        tk.Checkbutton(
            body,
            text="I've saved my recovery key somewhere safe",
            variable=saved,
            font=fonts.body,
            bg=palette.surface,
            fg=palette.text,
            activebackground=palette.surface,
            selectcolor=palette.field,
            anchor="w",
        ).pack(fill="x", pady=(px(8), px(4)))

        def done() -> None:
            if not saved.get():
                self._say("Tick the box once you've saved your recovery key.", error=True)
                return
            self._open(database)

        self._button(body, "Continue", done)
        self._finish(body)

    def show_recover(self, profile: Profile) -> None:
        """Unlock ``profile`` with its recovery key and set a new password."""
        body = self._page(
            "Forgot your password?",
            f"Enter the recovery key you saved when you made {profile.name}, "
            "then choose a new password.",
        )
        code = self._field(body, "Recovery key (XXXX-XXXX-…)", max_length=64)
        password = self._field(body, "New password", secret=True)
        confirm = self._field(body, "New password again", secret=True)

        def recover() -> None:
            if password.value() != confirm.value():
                self._say("The passwords don't match.", error=True)
                return

            def work() -> None:
                database = self.store.recover(profile.id, code.value(), password.value())
                database.notice = "Your password was reset. Your recovery key still works."
                self._open(database)

            self._run(work, "Checking your recovery key…")

        confirm.on_return(recover)
        self._button(body, "Reset password and unlock", recover)
        self._back(body, lambda: self.show_unlock(profile))
        self._finish(body, focus=code)

    def show_change_password(self, profile: Profile) -> None:
        """Change ``profile``'s password."""
        body = self._page(f"Change {profile.name}'s password")
        current = self._field(body, "Current password", secret=True)
        password = self._field(body, "New password", secret=True)
        confirm = self._field(body, "New password again", secret=True)

        def change() -> None:
            if password.value() != confirm.value():
                self._say("The new passwords don't match.", error=True)
                return

            def work() -> None:
                self.store.change_password(profile.id, current.value(), password.value())
                self.show_unlock(profile, "Password changed. Unlock with your new password.")

            self._run(work, "Changing your password…")

        confirm.on_return(change)
        self._button(body, "Change password", change)
        self._back(body, lambda: self.show_unlock(profile))
        self._finish(body, focus=current)

    def show_delete(self, profile: Profile) -> None:
        """Delete ``profile`` after checking its password."""
        body = self._page(
            f"Delete {profile.name}?",
            "This deletes the profile's tasks, journal, notes and backups for good.",
        )
        password = self._field(body, "Password", secret=True)

        def delete() -> None:
            if not messagebox.askyesno(
                APP_NAME,
                f"Delete {profile.name} and all its data? This can't be undone.",
                icon="warning",
                parent=self.root,
            ):
                return

            def work() -> None:
                self.store.delete(profile.id, password.value())
                if self.store.profiles():
                    self.show_picker(f"{profile.name} was deleted.")
                else:
                    self.show_create()

            self._run(work, "Deleting…")

        self._button(body, "Delete forever", delete, kind="danger")
        self._back(body, lambda: self.show_unlock(profile))
        self._finish(body, focus=password)

    # ----- opening -----

    def _open(self, database: Database) -> None:
        if self._page_frame is not None:
            self._page_frame.destroy()
            self._page_frame = None
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        self._on_open(database)

    def _quit_with(self, database: Database) -> None:
        database.close()
        self.root.destroy()

    def _run(self, work: Callable[[], None], busy: str = "Unlocking…") -> None:
        """Run ``work`` (which may take a moment for key stretching), showing errors."""
        if self._busy:
            return
        self._busy = True
        self._say(busy)
        self.root.configure(cursor="watch")
        self.root.update_idletasks()

        def go() -> None:
            try:
                work()
            except UserError as error:
                self._say(str(error), error=True)
            except OSError as error:
                self._say(f"Something went wrong saving your data: {error}", error=True)
            finally:
                self._busy = False
                if self.root.winfo_exists():
                    self.root.configure(cursor="")

        self.root.after(20, go)

    # ----- building blocks -----

    def _size_window(self) -> None:
        px = self.theme.px
        left, top, right, bottom = screen_work_area(self.root)
        width, height = min(px(560), right - left), min(px(680), bottom - top)
        x = left + (right - left - width) // 2
        y = top + max((bottom - top - height) // 3, 0)
        self.root.minsize(min(px(440), width), min(px(520), height))
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _page(self, title: str, subtitle: str = "") -> tk.Frame:
        """Clear the window and return the body of a fresh centred card."""
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px
        if self._page_frame is not None:
            self._page_frame.destroy()
        page = tk.Frame(self.root, bg=palette.bg)
        page.pack(fill="both", expand=True)
        self._page_frame = page
        tk.Label(page, text=APP_NAME, font=fonts.title, bg=palette.bg, fg=palette.text).pack(
            pady=(px(36), px(16))
        )
        card = Panel(
            page, self.theme, bg=palette.bg, fill=palette.surface, outline=palette.border,
            radius=18, padx=24, pady=22, shadow=True, fit="xy",
        )  # fmt: skip
        card.pack()
        body = card.inner
        tk.Frame(body, bg=palette.surface, width=px(CARD_WIDTH), height=0).pack()
        tk.Label(
            body, text=title, font=fonts.heading, bg=palette.surface, fg=palette.text, anchor="w"
        ).pack(fill="x")
        if subtitle:
            tk.Label(
                body,
                text=subtitle,
                font=fonts.body,
                bg=palette.surface,
                fg=palette.muted,
                anchor="w",
                justify="left",
                wraplength=px(CARD_WIDTH),
            ).pack(fill="x", pady=(px(4), 0))
        self._gap(body, 14)
        self._message = None
        return body

    def _finish(
        self, body: tk.Frame, message: str = "", *, error: bool = False, focus: Field | None = None
    ) -> None:
        """Add the message line under the card's contents and focus the first box."""
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px
        self._message = tk.Label(
            body,
            text="",
            font=fonts.small,
            bg=palette.surface,
            fg=palette.muted,
            anchor="w",
            justify="left",
            wraplength=px(CARD_WIDTH),
        )
        self._message.pack(fill="x", pady=(px(10), 0))
        if message:
            self._say(message, error=error)
        if focus is not None:
            self.root.after_idle(focus.focus_set)

    def _say(self, text: str, *, error: bool = False) -> None:
        if self._message is not None and self._message.winfo_exists():
            palette = self.theme.palette
            self._message.configure(text=text, fg=palette.red if error else palette.muted)

    def _gap(self, parent: tk.Misc, size: float) -> None:
        tk.Frame(parent, bg=self.theme.palette.surface, height=self.theme.px(size)).pack()

    def _field(
        self, parent: tk.Misc, placeholder: str, *, secret: bool = False, max_length: int = 0
    ) -> Field:
        palette = self.theme.palette
        field = Field(
            parent,
            self.theme,
            placeholder,
            bg=palette.surface,
            width=30,
            secret=secret,
            max_length=max_length or MAX_PASSWORD_LENGTH,
        )
        field.pack(fill="x", pady=(0, self.theme.px(10)))
        return field

    def _button(
        self, parent: tk.Misc, text: str, command: Callable[[], None], *, kind: str = "primary"
    ) -> Chip:
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px
        styles: dict[str, dict[str, Any]] = {
            "primary": {
                "fill": palette.primary,
                "fg": palette.on_primary,
                "hover_fill": palette.primary_hover,
            },
            "secondary": {
                "fill": palette.primary_soft,
                "fg": palette.primary,
                "hover_fill": mix(palette.primary_soft, palette.primary, 0.12),
            },
            "choice": {
                "fill": palette.field,
                "fg": palette.text,
                "hover_fill": palette.hover,
                "outline": palette.border,
            },
            "danger": {
                "fill": palette.red,
                "fg": palette.on_primary,
                "hover_fill": mix(palette.red, "#000000", 0.15),
            },
        }
        chip = Chip(
            parent,
            self.theme,
            text,
            bg=palette.surface,
            font=fonts.body_bold,
            command=command,
            padx=16,
            pady=9,
            **styles[kind],
        )
        chip.pack(pady=(0, px(8)))
        return chip

    def _links(self, parent: tk.Misc) -> tk.Frame:
        row = tk.Frame(parent, bg=self.theme.palette.surface)
        row.pack(pady=(self.theme.px(4), 0))
        return row

    def _link(
        self, parent: tk.Misc, text: str, command: Callable[[], None], *, danger: bool = False
    ) -> tk.Label:
        palette, fonts, px = self.theme.palette, self.theme.fonts, self.theme.px
        colour = palette.red if danger else palette.primary
        label = tk.Label(
            parent, text=text, font=fonts.small, bg=palette.surface, fg=colour, cursor="hand2"
        )
        label.pack(side="left", padx=px(8))
        label.bind("<Button-1>", lambda _event: command())
        return label

    def _back(self, parent: tk.Misc, command: Callable[[], None]) -> None:
        row = self._links(parent)
        self._link(row, "← Back", command)
