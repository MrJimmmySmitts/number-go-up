"""The profile picker and login.

Over :class:`~numbergoup.profiles.ProfileStore`: pick a profile and unlock
it, create one (the first takes over any unencrypted data), see the one-time
recovery key, reset a forgotten password with that key, change the password,
delete the profile, or add a profile made on a phone (it shows a code the phone
types; see :mod:`numbergoup.ui_qt.profile_taker`). When a profile is unlocked,
:attr:`LoginWindow.opened` is emitted with its :class:`Database`.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.palette import LIGHT, Palette
from numbergoup.profiles import (
    MAX_PASSWORD_LENGTH,
    MAX_PROFILE_NAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    Profile,
    ProfileStore,
)
from numbergoup.service.routine import mark_survey_due
from numbergoup.storage.database import Database
from numbergoup.sync.pairing import format_code
from numbergoup.ui_qt.profile_taker import ProfileTaker
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.windows.link_window import countdown_text

CARD_WIDTH = 400
W = TypeVar("W", bound=QWidget)
CLIPBOARD_CLEAR_MS = 60_000
TICK_MS = 1000


class LoginWindow(QWidget):
    """Pick a profile and unlock it, or make one."""

    opened = Signal(object)
    """Emitted with the unlocked profile's :class:`Database`."""

    def __init__(
        self,
        store: ProfileStore,
        *,
        import_from: Path | None = None,
        palette: Palette = LIGHT,
        confirm: Callable[[str], bool] | None = None,
        taker: Callable[[], ProfileTaker] | None = None,
    ) -> None:
        """Show the picker (or, with no profiles yet, the first-profile form).

        ``import_from`` is an unencrypted database that the first profile takes
        over. ``confirm`` asks a yes/no question (a dialog by default).
        ``taker`` makes what listens for a phone's profile (tests listen on localhost).
        """
        super().__init__()
        self.store = store
        self.colours = palette
        self._import_from = import_from
        self._confirm = confirm or self._ask
        self._pending: Database | None = None
        self._busy = False
        self._page: QWidget | None = None
        self._message: QLabel | None = None
        self._make_taker = taker or (lambda: ProfileTaker(store, parent=self))
        self._taker: ProfileTaker | None = None
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._show_countdown)
        self._countdown: QLabel | None = None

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
        self._card = named(QFrame(), "card")
        self._card.setFixedWidth(CARD_WIDTH + 48)
        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(palette.shadow))
        self._card.setGraphicsEffect(shadow)
        self._card_layout = QVBoxLayout(self._card)
        self._card_layout.setContentsMargins(24, 22, 24, 22)
        outer.addWidget(self._card, alignment=Qt.AlignmentFlag.AlignHCenter)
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
            self._button(
                body, profile.name, functools.partial(self.show_unlock, profile), "choice"
            )
        body.addSpacing(6)
        self._button(body, "+ New profile", self.show_create, "secondary")
        self._link(self._links(body), "Add a profile from a phone", self.show_take)
        self._finish(body, message)

    def show_unlock(self, profile: Profile, message: str = "", *, error: bool = False) -> None:
        """Ask for ``profile``'s password."""
        body = self._reset(profile.name, "Enter your password to unlock your data.")
        password = self._field(body, "Password", secret=True)

        def unlock() -> None:
            self._run(lambda: self._open(self.store.unlock(profile.id, password.text())))

        password.returnPressed.connect(unlock)
        self._button(body, "Unlock", unlock)
        links = self._links(body)
        self._link(links, "Forgot password?", functools.partial(self.show_recover, profile))
        self._link(links, "Change password", functools.partial(self.show_change_password, profile))
        self._link(links, "Delete", functools.partial(self.show_delete, profile), danger=True)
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
        body = self._reset("Create your profile" if first else "New profile", note)
        name = self._field(body, "Your name", max_length=MAX_PROFILE_NAME_LENGTH)
        password = self._field(body, f"Password ({MIN_PASSWORD_LENGTH}+ characters)", secret=True)
        again = self._field(body, "Password again", secret=True)

        def create() -> None:
            if password.text() != again.text():
                self._say("The passwords don't match.", error=True)
                return
            import_from = self._import_from if first else None

            def work() -> None:
                database, code = self.store.create(
                    name.text(), password.text(), import_from=import_from
                )
                if import_from is not None:
                    self._import_from = None
                else:
                    mark_survey_due(database)  # it starts with the routine survey
                self.show_recovery_code(database, code)

            self._run(work, "Creating your profile…")

        again.returnPressed.connect(create)
        self._button(body, "Create profile", create)
        if first:
            self._link(self._links(body), "Made a profile on your phone? Add it", self.show_take)
        else:
            self._back(body, self.show_picker)
        self._finish(body, focus=name)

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

        self._button(body, "Copy to clipboard", copy, "secondary")
        saved = QCheckBox("I've saved my recovery key somewhere safe")
        body.addWidget(saved)
        body.addSpacing(4)

        def done() -> None:
            if not saved.isChecked():
                self._say("Tick the box once you've saved your recovery key.", error=True)
                return
            self._open(database)

        self._button(body, "Continue", done)
        self._finish(body)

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
        self._button(body, "Reset password and unlock", recover)
        self._back(body, functools.partial(self.show_unlock, profile))
        self._finish(body, focus=code)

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
        self._button(body, "Change password", change)
        self._back(body, functools.partial(self.show_unlock, profile))
        self._finish(body, focus=current)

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
                if self.store.profiles():
                    self.show_picker(f"{profile.name} was deleted.")
                else:
                    self.show_create()

            self._run(work, "Deleting…")

        self._button(body, "Delete forever", delete, "danger")
        self._back(body, functools.partial(self.show_unlock, profile))
        self._finish(body, focus=password)

    # ----- a profile from a phone -----

    def show_take(self) -> None:
        """Show a code for a phone to give this computer the profile made there."""
        body = self._reset(
            "Add a profile from a phone",
            "On the phone, open Number Go Up, choose ⋮ then Add to a computer, and type this"
            " code. Both need to be on the same Wi-Fi.",
        )
        self._code = named(QLabel("—"), "recovery")
        self._code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._code.setMargin(14)
        body.addWidget(self._code)
        self._address = named(QLabel(""), "faint")
        self._address.setWordWrap(True)
        body.addWidget(self._address)
        self._countdown = named(QLabel(""), "small")
        body.addWidget(self._countdown)
        self._button(body, "New code", self._new_code, "secondary")
        self._back(body, self.show_picker if self.store.profiles() else self.show_create)
        self._finish(body)
        self._new_code()

    def _new_code(self) -> None:
        if self._taker is None:
            self._taker = self._make_taker()
            self._taker.received.connect(self._on_given)
            self._taker.failed.connect(self._on_give_failed)
        try:
            code, host, _port = self._taker.offer()
        except OSError as error:
            self._no_code(f"This computer couldn't listen for the phone: {error}", error=True)
            return
        self._code.setText(format_code(code))
        self._address.setText(
            f"If the phone can't find this computer, type its address there: {host}"
        )
        self._say("")
        self._show_countdown()
        self._tick.start(TICK_MS)

    def _show_countdown(self) -> None:
        if self._taker is None or self._countdown is None:
            return
        left = self._taker.seconds_left
        if left <= 0:
            self._no_code("That code has expired. Choose New code for another.")
            return
        self._countdown.setText(countdown_text(left))

    def _no_code(self, message: str, *, error: bool = False) -> None:
        self._tick.stop()
        self._code.setText("—")
        if self._countdown is not None:
            self._countdown.setText("")
        self._say(message, error=error)

    def _on_given(self, profile_id: str, phone: str) -> None:
        self._stop_taking()
        profile = self.store.profile(profile_id)
        self.show_unlock(
            profile,
            f"Added {profile.name} from {phone}. Unlock it with the password you use on"
            " the phone. While it's open here, the phone syncs with it.",
        )

    def _on_give_failed(self, reason: str) -> None:
        if self._taker is not None and self._taker.seconds_left <= 0:  # the code is used up
            self._no_code(f"{reason} Choose New code to try again.", error=True)
        else:
            self._say(reason, error=True)

    def _stop_taking(self) -> None:
        self._tick.stop()
        self._countdown = None
        if self._taker is not None:
            self._taker.stop()
            self._taker.received.disconnect(self._on_given)
            self._taker.failed.disconnect(self._on_give_failed)
            self._taker.deleteLater()
            self._taker = None

    # ----- opening and closing -----

    def _open(self, database: Database) -> None:
        self._pending = None
        self.opened.emit(database)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Stop listening for a phone, and close a profile left open on the recovery-key page."""
        self._stop_taking()
        if self._pending is not None:
            self._pending.close()
            self._pending = None
        super().closeEvent(event)

    def _ask(self, question: str) -> bool:
        answer = QMessageBox.warning(
            self,
            APP_NAME,
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _run(self, work: Callable[[], None], busy: str = "Unlocking…") -> None:
        """Run ``work`` (key stretching takes a moment), showing errors under the form."""
        if self._busy:
            return
        self._busy = True
        self._say(busy)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        def go() -> None:
            try:
                work()
            except UserError as error:
                self._say(str(error), error=True)
            except OSError as error:
                self._say(f"Something went wrong saving your data: {error}", error=True)
            finally:
                self._busy = False
                QApplication.restoreOverrideCursor()

        QTimer.singleShot(20, go)  # let the busy message paint first

    # ----- building blocks -----

    def _reset(self, title: str, subtitle: str = "") -> QVBoxLayout:
        """Replace the card's contents and return the new page's layout."""
        self._stop_taking()  # leaving the phone's page stops listening
        if self._page is not None:
            self._page.hide()
            self._page.deleteLater()
        self._page = QWidget()
        self._page.setObjectName("cardPage")
        body = QVBoxLayout(self._page)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(10)
        self._card_layout.addWidget(self._page)
        heading = named(QLabel(title), "heading")
        body.addWidget(heading)
        if subtitle:
            line = named(QLabel(subtitle), "subtitle")
            line.setWordWrap(True)
            body.addWidget(line)
        body.addSpacing(6)
        self._message = None
        return body

    def _finish(
        self,
        body: QVBoxLayout,
        message: str = "",
        *,
        error: bool = False,
        focus: QLineEdit | None = None,
    ) -> None:
        """Add the message line under the page and focus the first box."""
        self._message = named(QLabel(""), "message")
        self._message.setWordWrap(True)
        body.addWidget(self._message)
        if message:
            self._say(message, error=error)
        if self._page is not None:
            # Show the filled page now: a widget added to a visible window is only
            # shown later, too late for the sizing below to count it.
            self._page.show()
        if focus is not None:
            QTimer.singleShot(0, focus.setFocus)
        self._fit_card()

    def _fit_card(self) -> None:
        """Size the card to its contents at its real width.

        Word-wrapped labels only know their height once the width is known, and
        Qt doesn't pass that up through nested layouts, so set it explicitly.
        """
        self._card_layout.activate()
        height = self._card_layout.totalHeightForWidth(self._card.width())
        if height > 0:
            self._card.setFixedHeight(height)

    def message(self) -> str:
        """Return the message shown under the current page (for tests and tools)."""
        return self._message.text() if self._message is not None else ""

    def _say(self, text: str, *, error: bool = False) -> None:
        if self._message is not None:
            self._message.setText(text)
            set_kind(self._message, error=error)
            self._fit_card()

    def _field(
        self, body: QVBoxLayout, placeholder: str, *, secret: bool = False, max_length: int = 0
    ) -> QLineEdit:
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        field.setMaxLength(max_length or MAX_PASSWORD_LENGTH)
        colours = field.palette()
        colours.setColor(QPalette.ColorRole.PlaceholderText, QColor(self.colours.faint))
        field.setPalette(colours)
        if not secret:
            body.addWidget(field)
            return field
        field.setEchoMode(QLineEdit.EchoMode.Password)
        toggle = QPushButton("Show")
        toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        toggle.setToolTip("Show or hide the password")
        toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Tab goes field to field
        set_kind(toggle, kind="link")

        def flip() -> None:
            hidden = field.echoMode() == QLineEdit.EchoMode.Password
            field.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
            toggle.setText("Hide" if hidden else "Show")

        toggle.clicked.connect(lambda _checked=False: flip())
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(field, 1)
        row.addWidget(toggle)
        body.addLayout(row)
        return field

    def _button(
        self, body: QVBoxLayout, text: str, command: Callable[[], object], kind: str = "primary"
    ) -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setAutoDefault(True)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())
        if kind == "choice":
            body.addWidget(button)
        else:
            body.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
        return button

    @staticmethod
    def _links(body: QVBoxLayout) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addStretch(1)
        row.addStretch(1)
        body.addLayout(row)
        return row

    def _link(
        self, row: QHBoxLayout, text: str, command: Callable[[], object], *, danger: bool = False
    ) -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(button, kind="link", danger=danger)
        button.clicked.connect(lambda _checked=False: command())
        row.insertWidget(row.count() - 1, button)  # between the two stretches
        return button

    def _back(self, body: QVBoxLayout, command: Callable[[], object]) -> None:
        row = self._links(body)
        self._link(row, "← Back", command)


def named(widget: W, name: str) -> W:
    """Give ``widget`` an object name (the stylesheet styles some widgets by name)."""
    widget.setObjectName(name)
    return widget


def clear_if_unchanged(text: str) -> None:
    """Empty the clipboard if it still holds ``text`` (a copied recovery key)."""
    clipboard = QGuiApplication.clipboard()
    if clipboard.text() == text:
        clipboard.clear()
