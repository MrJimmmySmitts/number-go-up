"""The "Link a phone" window: a pairing QR code and the phones already linked."""

from __future__ import annotations

import functools
from datetime import datetime
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.text import short_date
from numbergoup.sync.pairing import format_code
from numbergoup.sync.peers import Peer
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.ui_qt.widgets.qr_code import QrCode

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import LinkHost

TICK_MS = 1000
NO_CODE = "—"


def label(text: str, name: str = "") -> QLabel:
    """Return a word-wrapped label with an object name (for the stylesheet)."""
    widget = QLabel(text)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


def last_synced_text(peer: Peer) -> str:
    """Return when ``peer`` last synced, for its row."""
    if not peer.last_synced:
        return "Not synced yet"
    try:
        when = datetime.fromisoformat(peer.last_synced)
    except ValueError:
        return "Synced"
    return f"Last synced {short_date(when.date())}, {when:%H:%M}"


def countdown_text(seconds: float) -> str:
    """Return how long a code has left, such as ``Works once, for 4:59``."""
    whole = int(seconds + 0.999)
    return f"Works once, for {whole // 60}:{whole % 60:02d}"


class LinkWindow(QWidget):
    """A separate window: show a code for a new phone, and manage linked ones."""

    def __init__(self, host: LinkHost) -> None:
        """Build the window and show a fresh code (the caller shows the window)."""
        super().__init__(host.dialog_parent(), Qt.WindowType.Window)
        self.host = host
        self.link = host.phone_link
        self.setWindowTitle(f"{APP_NAME} · Link a phone")
        self.setMinimumWidth(660)  # the layout sets the height: the QR code mustn't be squeezed
        self.setObjectName("page")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.restyle()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        card_frame = QFrame()
        card_frame.setObjectName("card")
        outer.addWidget(card_frame)
        card = QVBoxLayout(card_frame)
        card.setContentsMargins(22, 18, 22, 18)
        card.setSpacing(10)
        card.addWidget(label("Link a phone", "heading"))
        card.addWidget(
            label(
                "Open Number Go Up on your phone, choose Link to a computer and type this code."
                " The phone needs to be on the same Wi-Fi. Then unlock it there with this"
                " profile's password.",
                "subtitle",
            )
        )

        body = QHBoxLayout()
        body.setSpacing(24)
        card.addLayout(body, 1)

        pairing = QVBoxLayout()
        pairing.setSpacing(8)
        self.qr = QrCode()
        pairing.addWidget(self.qr, alignment=Qt.AlignmentFlag.AlignHCenter)
        pairing.addWidget(label("Code for the phone:", "small"))
        self.code = label(NO_CODE, "recovery")
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.code.setMinimumHeight(44)
        pairing.addWidget(self.code)
        self.address = label("", "faint")
        pairing.addWidget(self.address)
        self.countdown = label("", "small")
        pairing.addWidget(self.countdown)
        self.new_code_button = QPushButton("New code")
        self.new_code_button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(self.new_code_button, kind="secondary", size="small")
        self.new_code_button.clicked.connect(lambda _checked=False: self.new_code())
        pairing.addWidget(self.new_code_button, alignment=Qt.AlignmentFlag.AlignLeft)
        pairing.addStretch(1)
        body.addLayout(pairing)

        linked = QVBoxLayout()
        linked.setSpacing(8)
        linked.addWidget(label("Linked phones", "strong"))
        self.devices = QVBoxLayout()
        self.devices.setSpacing(6)
        linked.addLayout(self.devices)
        linked.addStretch(1)
        linked.addWidget(
            label(
                "Phones sync while Number Go Up is open on this computer."
                " Unlinking turns a phone away: to link it again, remove the profile on the"
                " phone and pair it again.",
                "faint",
            )
        )
        body.addLayout(linked, 1)

        self.message = label("", "message")
        card.addWidget(self.message)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.link.paired.connect(self._on_paired)
        self.link.synced.connect(self._on_synced)
        self.link.failed.connect(self._on_failed)
        self.new_code()
        self.refresh_devices()
        self.resize(self.sizeHint().expandedTo(self.minimumSizeHint()))

    def restyle(self) -> None:
        """Apply the current theme."""
        self.setStyleSheet(stylesheet(self.host.colours))

    # ----- the code -----

    def new_code(self) -> None:
        """Show a fresh code (the old one stops working)."""
        try:
            invite = self.link.offer()
        except OSError as error:
            self._show_no_code(f"This computer couldn't listen for phones: {error}", error=True)
            return
        self.qr.set_text(invite.to_text())
        self.code.setText(format_code(invite.code))
        self.address.setText(f"This computer: {invite.host}, port {invite.port}")
        self._say("")
        self._tick()
        self._timer.start(TICK_MS)

    def _tick(self) -> None:
        left = self.link.seconds_left
        if left <= 0:
            self._show_no_code("That code has expired. Choose New code for another.")
            return
        self.countdown.setText(countdown_text(left))

    def _show_no_code(self, message: str, *, error: bool = False) -> None:
        self._timer.stop()
        self.qr.set_text("")
        self.code.setText(NO_CODE)
        self.countdown.setText("")
        self._say(message, error=error)

    # ----- what phones do -----

    def _on_paired(self, name: str) -> None:
        self.link.cancel_offer()
        self._show_no_code(
            f"{name} has the profile. Unlock it there with this profile's password;"
            " it will show here after its first sync."
        )

    def _on_synced(self, _result: object) -> None:
        self.refresh_devices()

    def _on_failed(self, reason: str) -> None:
        if self._timer.isActive() and self.link.seconds_left <= 0:  # a wrong code uses it up
            self._show_no_code(f"{reason} Choose New code to try again.", error=True)
        else:
            self._say(reason, error=True)

    def _say(self, message: str, *, error: bool = False) -> None:
        self.message.setText(message)
        set_kind(self.message, error=error)

    # ----- linked phones -----

    def refresh_devices(self) -> None:
        """Redraw the list of linked phones."""
        while self.devices.count():
            item = self.devices.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        peers = self.link.devices()
        if not peers:
            self.devices.addWidget(label("No phones yet.", "small"))
            return
        for peer in peers:
            self.devices.addWidget(self._device_row(peer))

    def _device_row(self, peer: Peer) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        text = QVBoxLayout()
        text.setSpacing(0)
        text.addWidget(label(peer.name or "Phone", "strong"))
        text.addWidget(label(last_synced_text(peer), "small"))
        layout.addLayout(text, 1)
        unlink = QPushButton("Unlink")
        unlink.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(unlink, kind="link", danger=True)
        unlink.clicked.connect(functools.partial(self.unlink, peer))
        layout.addWidget(unlink)
        return row

    def unlink(self, peer: Peer, _checked: bool = False, *, confirm: bool = True) -> None:
        """Forget ``peer`` and turn it away, after asking."""
        name = peer.name or "this phone"
        if confirm:
            answer = QMessageBox.question(
                self,
                APP_NAME,
                f"Unlink {name}? It won't be able to sync with this profile any more.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        if self.host.call(self.link.unlink, peer.device) is not None:
            self.host.say(f"Unlinked {name}.")
            self.refresh_devices()

    # ----- closing -----

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Stop offering the code, then tell the main window."""
        self._timer.stop()
        self.link.cancel_offer()
        for signal, slot in (
            (self.link.paired, self._on_paired),
            (self.link.synced, self._on_synced),
            (self.link.failed, self._on_failed),
        ):
            signal.disconnect(slot)
        super().closeEvent(event)
        self.host.close_link()
