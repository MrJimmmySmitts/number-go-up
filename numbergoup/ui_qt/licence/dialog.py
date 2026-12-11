"""The Full version window (Qt): what it adds, and where a licence key is pasted.

With a key kept, it says so and offers to remove it. A key that's refused is
explained in the window, which stays open with what was pasted.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from numbergoup.design import SPACE_S, SPACE_XL
from numbergoup.domain.errors import UserError
from numbergoup.ui_qt.style import set_kind, stylesheet
from numbergoup.wording.licence import (
    KEY_HINT,
    TITLE,
    adds_lines,
    owned_text,
    store_link,
)

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import DialogHost


class LicenceDialog(QDialog):
    """Paste a licence key to unlock the full version, or see (and remove) the one kept."""

    def __init__(self, host: DialogHost) -> None:
        """Build the window for ``host``'s profile."""
        super().__init__(host.dialog_parent())
        self.host = host
        palette = host.colours
        self.setWindowTitle(TITLE)
        self.setObjectName("page")
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        box = QVBoxLayout(self)
        box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        box.setSpacing(SPACE_S)
        heading = QLabel(TITLE.upper())
        heading.setObjectName("tiny")
        box.addWidget(heading)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        link = store_link()
        if link:
            where = QLabel(f'<a href="{link}">Get a key</a>')
            where.setOpenExternalLinks(True)
            where.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            box.addWidget(where)
        self.key_field = QPlainTextEdit()
        self.key_field.setPlaceholderText(KEY_HINT)
        self.key_field.setFixedHeight(76)
        self.key_field.setMinimumWidth(420)
        box.addWidget(self.key_field)
        self.message = QLabel("")
        self.message.setObjectName("message")
        self.message.setWordWrap(True)
        self.message.hide()
        box.addWidget(self.message)

        buttons = QHBoxLayout()
        self.remove_button = QPushButton("Remove the key")
        self.remove_button.setToolTip("Take the key off this profile (and its linked devices)")
        set_kind(self.remove_button, kind="link")
        self.remove_button.clicked.connect(lambda _checked=False: self.remove())
        buttons.addWidget(self.remove_button)
        buttons.addStretch(1)
        close = QPushButton("Close")
        close.setToolTip("Close this window")
        set_kind(close, kind="secondary")
        close.clicked.connect(lambda _checked=False: self.reject())
        self.unlock_button = QPushButton("Unlock")
        self.unlock_button.setToolTip("Check the key and unlock the full version")
        set_kind(self.unlock_button, kind="primary")
        self.unlock_button.setDefault(True)
        self.unlock_button.clicked.connect(lambda _checked=False: self.unlock())
        buttons.addWidget(close)
        buttons.addWidget(self.unlock_button)
        box.addLayout(buttons)
        self.show_state()

    def show_state(self) -> None:
        """Say what's unlocked, and offer what fits: pasting a key, or removing the one kept."""
        licence = self.host.book.licence.current()
        if licence is None:
            self.summary.setText("\n".join(adds_lines()))
        else:
            self.summary.setText(owned_text(licence))
        self.key_field.setVisible(licence is None)
        self.unlock_button.setVisible(licence is None)
        self.remove_button.setVisible(licence is not None)

    def unlock(self) -> None:
        """Check the pasted key and keep it; say why if it's refused."""
        try:
            self.host.book.licence.enter(self.key_field.toPlainText())
        except UserError as error:
            self.say(str(error), error=True)
            return
        self.key_field.clear()
        self.say("Unlocked. Thank you for buying Number Go Up!")
        self.show_state()

    def remove(self) -> None:
        """Forget the key (nothing made is deleted)."""
        self.host.book.licence.remove()
        self.say("The key is removed. Everything you made is still here.")
        self.show_state()

    def say(self, text: str, *, error: bool = False) -> None:
        """Show ``text`` under the key, in red if it's an ``error``."""
        self.message.setText(text)
        set_kind(self.message, error=error)
        self.message.show()
