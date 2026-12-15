"""The profile picker and login.

Over :class:`~numbergoup.profiles.ProfileStore`: pick a profile and unlock
it, create one (the first can bring in data from before profiles, if asked), see the one-time
recovery key, reset a forgotten password with that key, change the password,
delete the profile, or add a profile made on a phone (it shows a code the phone
types; see :mod:`numbergoup.ui_qt.profile_taker`). When a profile is unlocked,
:attr:`LoginWindow.opened` is emitted with its :class:`Database`.

The card and its building blocks live in :mod:`~numbergoup.ui_qt.windows.login_card`,
the phone's page in :mod:`~numbergoup.ui_qt.windows.login_take`, and running the
slow work in :mod:`~numbergoup.ui_qt.windows.busy`; this window puts the pages together.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.domain.constants import APP_NAME
from numbergoup.palette import DEFAULT_THEME
from numbergoup.profiles import (
    MAX_PROFILE_NAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    Profile,
    ProfileStore,
)
from numbergoup.remember import RememberMe
from numbergoup.service.routine import mark_survey_due
from numbergoup.storage.database import Database
from numbergoup.storage.old_data import OldData, remove_daybook_files
from numbergoup.ui_qt.profile_taker import ProfileTaker
from numbergoup.ui_qt.style import stylesheet
from numbergoup.ui_qt.windows.busy import BusyRunner
from numbergoup.ui_qt.windows.login_card import (
    LoginCard,
    back,
    button,
    field,
    link,
    links,
    named,
    remember_box,
)
from numbergoup.ui_qt.windows.login_take import PhoneTake

CLIPBOARD_CLEAR_MS = 60_000


class LoginWindow(QWidget):
    """Pick a profile and unlock it, or make one."""

    opened = Signal(object)
    """Emitted with the unlocked profile's :class:`Database`."""

    def __init__(
        self,
        store: ProfileStore,
        *,
        import_from: OldData | None = None,
        palette: Palette = DEFAULT_THEME,
        confirm: Callable[[str], bool] | None = None,
        taker: Callable[[], ProfileTaker] | None = None,
        remember: RememberMe | None = None,
    ) -> None:
        """Show the picker (or, with no profiles yet, the first-profile form).

        ``import_from`` is data from before profiles that the first profile can
        bring in, if the person ticks the box. ``confirm`` asks a yes/no question (a
        dialog by default).
        ``taker`` makes what listens for a phone's profile (tests listen on localhost).
        ``remember`` offers Remember me on the unlock page, if this computer can keep a key.
        """
        super().__init__()
        self.store = store
        self.remember = remember or RememberMe(store, None)
        self.colours = palette
        self._import_from = import_from
        self._confirm = confirm or self._ask
        self._pending: Database | None = None
        self._daybook: OldData | None = None  # brought in: offer to delete its files
        self._runner = BusyRunner(self._say)
        self.card = LoginCard(palette)
        self.take = PhoneTake(
            self,
            taker or (lambda: ProfileTaker(store, parent=self)),
            self._say,
            self._on_given,
        )

        self.setObjectName("page")
        self.setWindowTitle(APP_NAME)
        self.setStyleSheet(stylesheet(palette))
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.resize(560, 680)
        self.setMinimumSize(440, 520)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 36, 24, 24)
        title = named(QLabel(APP_NAME), "appTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(title)
        outer.addSpacing(16)
        outer.addWidget(self.card, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(1)

        if store.profiles():
            self.show_picker()
        else:
            self.show_create()

    # ----- pages -----

    def show_picker(self, message: str = "") -> None:
        """List the profiles to choose from."""
        body = self._reset("Who's using it?", "Pick your profile to unlock it.")
        for profile in self.store.profiles():
            button(body, profile.name, functools.partial(self.show_unlock, profile), "choice")
        body.addSpacing(6)
        button(body, "+ New profile", self.show_create, "secondary")
        link(links(body), "Add a profile from a phone", self.show_take)
        self.card.finish(body, message)

    def show_unlock(self, profile: Profile, message: str = "", *, error: bool = False) -> None:
        """Ask for ``profile``'s password."""
        body = self._reset(profile.name, "Enter your password to unlock your data.")
        password = self._field(body, "Password", secret=True)
        keep = remember_box(body, self.remember, profile.id)

        def unlock() -> None:
            text, ticked = password.text(), keep.isChecked()
            self._run(lambda: self._open(self.remember.unlock(profile.id, text, remember=ticked)))

        password.returnPressed.connect(unlock)
        button(body, "Unlock", unlock)
        row = links(body)
        link(row, "Forgot password?", functools.partial(self.show_recover, profile))
        link(row, "Change password", functools.partial(self.show_change_password, profile))
        link(row, "Delete", functools.partial(self.show_delete, profile), danger=True)
        back(body, self.show_picker)
        self.card.finish(body, message, error=error, focus=password)

    def show_create(self) -> None:
        """Ask for a new profile's name and password."""
        first = not self.store.profiles()
        note = "Everything in a profile is encrypted with its password."
        body = self._reset("Create your profile" if first else "New profile", note)
        name = self._field(body, "Your name", max_length=MAX_PROFILE_NAME_LENGTH)
        password = self._field(body, f"Password ({MIN_PASSWORD_LENGTH}+ characters)", secret=True)
        again = self._field(body, "Password again", secret=True)
        old = self._import_from if first else None
        bring = None
        if old is not None:
            bring = QCheckBox(f"Bring in my tasks, journal and notes from {old.origin}")
            bring.setChecked(True)
            body.addWidget(bring)

        def create() -> None:
            if password.text() != again.text():
                self._say("The passwords don't match.", error=True)
                return
            import_from = old if bring is not None and bring.isChecked() else None

            def work() -> None:
                database, code = self.store.create(
                    name.text(), password.text(), import_from=import_from
                )
                if import_from is not None:
                    self._import_from = None
                    self._daybook = import_from if import_from.daybook else None
                else:
                    mark_survey_due(database)  # it starts with the routine survey
                self.show_recovery_code(database, code)

            self._run(work, "Creating your profile…")

        again.returnPressed.connect(create)
        button(body, "Create profile", create)
        if first:
            link(links(body), "Made a profile on your phone? Add it", self.show_take)
        else:
            back(body, self.show_picker)
        self.card.finish(body, focus=name)

    def show_recovery_code(self, database: Database, code: str) -> None:
        """Show the one-time recovery key, then open the profile."""
        self._pending = database
        body = self._reset(
            "Save your recovery key",
            "If you forget your password, this key is the only way back into your data. "
            "Write it down or keep it in a password manager. It won't be shown again.",
        )
        groups = code.split("-")
        half = len(groups) // 2
        shown = QLabel("-".join(groups[:half]) + "-\n" + "-".join(groups[half:]))
        shown.setObjectName("recovery")
        shown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        # The margin is set here, not in the stylesheet, so the label sizes itself to fit.
        shown.setMargin(14)
        body.addWidget(shown)
        body.addSpacing(10)

        def copy() -> None:
            clipboard = QGuiApplication.clipboard()
            clipboard.setText(code)
            QTimer.singleShot(CLIPBOARD_CLEAR_MS, functools.partial(clear_if_unchanged, code))
            self._say("Copied. It'll be cleared from the clipboard in a minute.")

        button(body, "Copy to clipboard", copy, "secondary")
        saved = QCheckBox("I've saved my recovery key somewhere safe")
        body.addWidget(saved)
        body.addSpacing(4)

        def done() -> None:
            if not saved.isChecked():
                self._say("Tick the box once you've saved your recovery key.", error=True)
                return
            self._offer_to_remove_daybook()
            self._open(database)

        button(body, "Continue", done)
        self.card.finish(body)

    def show_recover(self, profile: Profile) -> None:
        """Unlock ``profile`` with its recovery key and set a new password."""
        body = self._reset(
            "Forgot your password?",
            f"Enter the recovery key you saved when you made {profile.name}, "
            "then choose a new password.",
        )
        code = self._field(body, "Recovery key (XXXX-XXXX-…)", max_length=64)
        password = self._field(body, "New password", secret=True)
        again = self._field(body, "New password again", secret=True)

        def recover() -> None:
            if password.text() != again.text():
                self._say("The passwords don't match.", error=True)
                return

            def work() -> None:
                database = self.store.recover(profile.id, code.text(), password.text())
                database.notice = "Your password was reset. Your recovery key still works."
                self._open(database)

            self._run(work, "Checking your recovery key…")

        again.returnPressed.connect(recover)
        button(body, "Reset password and unlock", recover)
        back(body, functools.partial(self.show_unlock, profile))
        self.card.finish(body, focus=code)

    def show_change_password(self, profile: Profile) -> None:
        """Change ``profile``'s password."""
        body = self._reset(f"Change {profile.name}'s password")
        current = self._field(body, "Current password", secret=True)
        password = self._field(body, "New password", secret=True)
        again = self._field(body, "New password again", secret=True)

        def change() -> None:
            if password.text() != again.text():
                self._say("The new passwords don't match.", error=True)
                return

            def work() -> None:
                self.store.change_password(profile.id, current.text(), password.text())
                self.show_unlock(profile, "Password changed. Unlock with your new password.")

            self._run(work, "Changing your password…")

        again.returnPressed.connect(change)
        button(body, "Change password", change)
        back(body, functools.partial(self.show_unlock, profile))
        self.card.finish(body, focus=current)

    def show_delete(self, profile: Profile) -> None:
        """Delete ``profile`` after checking its password."""
        body = self._reset(
            f"Delete {profile.name}?",
            "This deletes the profile's tasks, journal, notes and backups for good.",
        )
        password = self._field(body, "Password", secret=True)

        def delete() -> None:
            if not self._confirm(f"Delete {profile.name} and all its data? This can't be undone."):
                return

            def work() -> None:
                self.store.delete(profile.id, password.text())
                self.remember.forget(profile.id)
                if self.store.profiles():
                    self.show_picker(f"{profile.name} was deleted.")
                else:
                    self.show_create()

            self._run(work, "Deleting…")

        button(body, "Delete forever", delete, "danger")
        back(body, functools.partial(self.show_unlock, profile))
        self.card.finish(body, focus=password)

    # ----- a profile from a phone (see ui_qt.windows.login_take) -----

    def show_take(self) -> None:
        """Show a code for a phone to give this computer the profile made there."""
        body = self._reset(
            "Add a profile from a phone",
            "On the phone, open Number Go Up, choose ⋮ then Add to a computer, and type this"
            " code. Both need to be on the same Wi-Fi.",
        )
        self.take.add_to(body)
        back(body, self.show_picker if self.store.profiles() else self.show_create)
        self.card.finish(body)
        self.take.new_code()

    def _on_given(self, profile_id: str, phone: str) -> None:
        profile = self.store.profile(profile_id)
        self.show_unlock(
            profile,
            f"Added {profile.name} from {phone}. Unlock it with the password you use on"
            " the phone. While it's open here, the phone syncs with it.",
        )

    # ----- opening and closing -----

    def _open(self, database: Database) -> None:
        self._pending = None
        self.opened.emit(database)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Stop listening for a phone, and close a profile left open on the recovery-key page."""
        self.take.stop()
        if self._pending is not None:
            self._pending.close()
            self._pending = None
        super().closeEvent(event)

    def _offer_to_remove_daybook(self) -> None:
        """Ask once whether to delete Daybook's unencrypted files, now its data is in."""
        old, self._daybook = self._daybook, None
        if old is not None and self._confirm(
            "Your Daybook data is now in this profile, encrypted. Daybook's own copy is "
            f"still in {old.source.parent}, unencrypted.\n\n"
            "Delete Daybook's copy? This can't be undone."
        ):
            remove_daybook_files(old)

    def _ask(self, question: str) -> bool:
        answer = QMessageBox.warning(
            self,
            APP_NAME,
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    @property
    def busy(self) -> bool:
        """Return whether slow work (unlocking, creating a profile…) is under way."""
        return self._runner.busy

    def _run(self, work: Callable[[], None], busy: str = "Unlocking…") -> None:
        """Run ``work`` (key stretching takes a moment), showing errors under the form."""
        self._runner.run(work, busy)

    # ----- the card (see ui_qt.windows.login_card) -----

    def _reset(self, title: str, subtitle: str = "") -> QVBoxLayout:
        """Replace the card's contents and return the new page's layout."""
        self.take.stop()  # leaving the phone's page stops listening
        return self.card.reset(title, subtitle)

    def message(self) -> str:
        """Return the message shown under the current page (for tests and tools)."""
        return self.card.message()

    def _say(self, text: str, *, error: bool = False) -> None:
        self.card.say(text, error=error)

    def _field(
        self, body: QVBoxLayout, placeholder: str, *, secret: bool = False, max_length: int = 0
    ) -> QLineEdit:
        return field(body, placeholder, self.colours, secret=secret, max_length=max_length)


def clear_if_unchanged(text: str) -> None:
    """Empty the clipboard if it still holds ``text`` (a copied recovery key)."""
    clipboard = QGuiApplication.clipboard()
    if clipboard.text() == text:
        clipboard.clear()
