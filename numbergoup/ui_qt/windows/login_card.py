"""The login window's card: one page of a form at a time, with a message line under it.

Also the building blocks each page is made of: boxes to type in, buttons, rows
of links, and the Remember me box.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.profiles import MAX_PASSWORD_LENGTH
from numbergoup.remember import RememberMe
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from sketchkit.palette import Palette

CARD_WIDTH = 400
TIP_REMEMBER = (
    "Opens this profile without its password next time, on this computer only. Its key is"
    " kept locked to your account here, never your password. Lock profile, in Settings,"
    " turns it off."
)
W = TypeVar("W", bound=QWidget)


def named(widget: W, name: str) -> W:
    """Give ``widget`` an object name (the stylesheet styles some widgets by name)."""
    widget.setObjectName(name)
    return widget


class LoginCard(QFrame):
    """The raised card holding the current page and its message line."""

    def __init__(self, palette: Palette) -> None:
        """Make an empty card with a shadow in ``palette``'s colour."""
        super().__init__()
        self.setObjectName("card")
        self.setFixedWidth(CARD_WIDTH + 48)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(palette.shadow))
        self.setGraphicsEffect(shadow)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        self._page: QWidget | None = None
        self._message: QLabel | None = None

    def reset(self, title: str, subtitle: str = "") -> QVBoxLayout:
        """Replace the card's contents and return the new page's layout."""
        if self._page is not None:
            self._page.hide()
            self._page.deleteLater()
        self._page = QWidget()
        self._page.setObjectName("cardPage")
        body = QVBoxLayout(self._page)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(SPACE_S)
        self._layout.addWidget(self._page)
        heading = named(QLabel(title), "heading")
        body.addWidget(heading)
        if subtitle:
            line = named(QLabel(subtitle), "subtitle")
            line.setWordWrap(True)
            body.addWidget(line)
        body.addSpacing(SPACE_S)
        self._message = None
        return body

    def finish(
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
            self.say(message, error=error)
        if self._page is not None:
            # Show the filled page now: a widget added to a visible window is only
            # shown later, too late for the sizing below to count it.
            self._page.show()
        if focus is not None:
            QTimer.singleShot(0, focus.setFocus)
        self.fit()

    def fit(self) -> None:
        """Size the card to its contents at its real width.

        Word-wrapped labels only know their height once the width is known, and
        Qt doesn't pass that up through nested layouts, so set it explicitly.
        """
        self._layout.activate()
        height = self._layout.totalHeightForWidth(self.width())
        if height > 0:
            self.setFixedHeight(height)

    def message(self) -> str:
        """Return the message shown under the current page."""
        return self._message.text() if self._message is not None else ""

    def say(self, text: str, *, error: bool = False) -> None:
        """Show ``text`` under the current page (once it's finished)."""
        if self._message is not None:
            self._message.setText(text)
            set_kind(self._message, error=error)
            self.fit()


def field(
    body: QVBoxLayout,
    placeholder: str,
    palette: Palette,
    *,
    secret: bool = False,
    max_length: int = 0,
) -> QLineEdit:
    """Add a box to type in; a ``secret`` one hides what's typed, with Show to see it."""
    box = QLineEdit()
    box.setPlaceholderText(placeholder)
    box.setMaxLength(max_length or MAX_PASSWORD_LENGTH)
    colours = box.palette()
    colours.setColor(QPalette.ColorRole.PlaceholderText, QColor(palette.faint))
    box.setPalette(colours)
    if not secret:
        body.addWidget(box)
        return box
    box.setEchoMode(QLineEdit.EchoMode.Password)
    toggle = QPushButton("Show")
    toggle.setCursor(Qt.CursorShape.PointingHandCursor)
    toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Tab goes field to field
    set_kind(toggle, kind="link")

    def flip() -> None:
        hidden = box.echoMode() == QLineEdit.EchoMode.Password
        box.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        toggle.setText("Hide" if hidden else "Show")

    toggle.clicked.connect(lambda _checked=False: flip())
    row = QHBoxLayout()
    row.setSpacing(SPACE_S)
    row.addWidget(box, 1)
    row.addWidget(toggle)
    body.addLayout(row)
    return box


def button(
    body: QVBoxLayout, text: str, command: Callable[[], object], kind: str = "primary"
) -> QPushButton:
    """Add a button (a full-width one for a ``choice``, otherwise centred)."""
    made = QPushButton(text)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    made.setAutoDefault(True)
    set_kind(made, kind=kind)
    made.clicked.connect(lambda _checked=False: command())
    if kind == "choice":
        body.addWidget(made)
    else:
        body.addWidget(made, alignment=Qt.AlignmentFlag.AlignHCenter)
    return made


def links(body: QVBoxLayout) -> QHBoxLayout:
    """Add a centred row for links."""
    row = QHBoxLayout()
    row.setSpacing(4)
    row.addStretch(1)
    row.addStretch(1)
    body.addLayout(row)
    return row


def link(
    row: QHBoxLayout, text: str, command: Callable[[], object], *, danger: bool = False
) -> QPushButton:
    """Add a link to a row made by :func:`links`."""
    made = QPushButton(text)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    set_kind(made, kind="link", danger=danger)
    made.clicked.connect(lambda _checked=False: command())
    row.insertWidget(row.count() - 1, made)  # between the two stretches
    return made


def back(body: QVBoxLayout, command: Callable[[], object]) -> None:
    """Add a "← Back" link."""
    link(links(body), "← Back", command)


def remember_box(body: QVBoxLayout, remember: RememberMe, profile_id: str) -> QCheckBox:
    """Add the Remember me box for ``profile_id`` (ticked if it's remembered) and return it.

    It's left out, unticked, where this computer has nowhere safe to keep a key.
    """
    box = QCheckBox("Remember me on this computer")
    box.setToolTip(TIP_REMEMBER)
    box.setChecked(remember.is_remembered(profile_id))
    if remember.available:
        body.addWidget(box)
    return box
