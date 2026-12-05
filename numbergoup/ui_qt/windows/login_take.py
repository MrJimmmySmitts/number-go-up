"""The login window's "Add a profile from a phone" page: a code the phone types, and listening.

See :mod:`numbergoup.ui_qt.profile_taker` for the listening itself.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import QLabel

from numbergoup.sync.pairing import format_code
from numbergoup.ui_qt.windows.link_window import countdown_text
from numbergoup.ui_qt.windows.login_card import button, named

if TYPE_CHECKING:
    from PySide6.QtWidgets import QVBoxLayout

    from numbergoup.ui_qt.profile_taker import ProfileTaker

TICK_MS = 1000
NO_CODE = "—"


class PhoneTake(QObject):
    """Shows a code for a phone to give its profile, listens for it, and counts down."""

    def __init__(
        self,
        parent: QObject,
        make_taker: Callable[[], ProfileTaker],
        say: Callable[..., None],
        given: Callable[[str, str], None],
    ) -> None:
        """``given(profile_id, phone)`` is called once a phone has given its profile."""
        super().__init__(parent)
        self._make_taker = make_taker
        self._say = say
        self._given = given
        self.taker: ProfileTaker | None = None
        """What's listening for the phone, while the page is showing."""
        self._tick = QTimer(self)
        self._tick.timeout.connect(self.show_countdown)
        self.code = named(QLabel(NO_CODE), "recovery")
        self.address = named(QLabel(""), "faint")
        self.countdown: QLabel | None = None

    def add_to(self, body: QVBoxLayout) -> None:
        """Add the code, the address, the countdown and New code to a page."""
        self.code = named(QLabel(NO_CODE), "recovery")
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.code.setMargin(14)
        body.addWidget(self.code)
        self.address = named(QLabel(""), "faint")
        self.address.setWordWrap(True)
        body.addWidget(self.address)
        self.countdown = named(QLabel(""), "small")
        body.addWidget(self.countdown)
        button(body, "New code", self.new_code, "secondary")

    def new_code(self) -> None:
        """Start listening (if need be) and show a fresh code."""
        if self.taker is None:
            self.taker = self._make_taker()
            self.taker.received.connect(self._on_given)
            self.taker.failed.connect(self._on_failed)
        try:
            code, host, _port = self.taker.offer()
        except OSError as error:
            self._no_code(f"This computer couldn't listen for the phone: {error}", error=True)
            return
        self.code.setText(format_code(code))
        self.address.setText(
            f"If the phone can't find this computer, type its address there: {host}"
        )
        self._say("")
        self.show_countdown()
        self._tick.start(TICK_MS)

    def show_countdown(self) -> None:
        """Show how long the code has left (or that it has expired)."""
        if self.taker is None or self.countdown is None:
            return
        left = self.taker.seconds_left
        if left <= 0:
            self._no_code("That code has expired. Choose New code for another.")
            return
        self.countdown.setText(countdown_text(left))

    def stop(self) -> None:
        """Stop listening (the page is going)."""
        self._tick.stop()
        self.countdown = None
        if self.taker is not None:
            self.taker.stop()
            self.taker.received.disconnect(self._on_given)
            self.taker.failed.disconnect(self._on_failed)
            self.taker.deleteLater()
            self.taker = None

    def _no_code(self, message: str, *, error: bool = False) -> None:
        self._tick.stop()
        self.code.setText(NO_CODE)
        if self.countdown is not None:
            self.countdown.setText("")
        self._say(message, error=error)

    def _on_given(self, profile_id: str, phone: str) -> None:
        self.stop()
        self._given(profile_id, phone)

    def _on_failed(self, reason: str) -> None:
        if self.taker is not None and self.taker.seconds_left <= 0:  # the code is used up
            self._no_code(f"{reason} Choose New code to try again.", error=True)
        else:
            self._say(reason, error=True)
