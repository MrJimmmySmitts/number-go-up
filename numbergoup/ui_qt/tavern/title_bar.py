"""The Tavern's title bar: its name, today's summary, and the main buttons."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.domain.constants import APP_NAME
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.tavern.settings_menu import SettingsButton

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TitleHost

TITLE = "The Tavern"
UNLOCK_TEXT = "🔓  Unlock Mode"
LOCK_TEXT = "🔒  Lock layout"


def _label(text: str, name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    return label


class TitleBar(QFrame):
    """The Tavern's title, the app's name and today's summary; Records, Unlock, Settings, Mini."""

    def __init__(self, host: TitleHost, parent: QWidget | None = None) -> None:
        """Build the bar for ``host``."""
        super().__init__(parent)
        self._host = host
        self.setObjectName("titleBar")
        row = QHBoxLayout(self)
        row.setContentsMargins(28, 14, 22, 14)
        row.setSpacing(10)

        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(_label(" ".join(APP_NAME.upper()), "kicker"))
        title_row = QHBoxLayout()
        title_row.setSpacing(18)
        title_row.addWidget(_label(TITLE, "tavernTitle"))
        self.info = _label("", "titleInfo")
        title_row.addWidget(self.info, alignment=Qt.AlignmentFlag.AlignBottom)
        title_row.addStretch(1)
        names.addLayout(title_row)
        row.addLayout(names, 1)

        self.records = self._button("◆  Records", host.open_records)
        self.reset = self._button("↺  Reset layout", self._reset)
        self.unlock = self._button(UNLOCK_TEXT, lambda: host.set_unlocked(not host.unlocked))
        self.settings = SettingsButton(host)
        self.mini = self._button("Mini view", host.open_mini)
        set_kind(self.mini, accent=True)
        for button in (self.records, self.reset, self.unlock, self.settings, self.mini):
            row.addWidget(button, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.show_unlocked(host.unlocked)

    def _button(self, text: str, command: Callable[[], object], kind: str = "bar") -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())
        return button

    def _reset(self) -> None:
        self._host.reset_layout()

    def set_info(self, text: str) -> None:
        """Show ``text`` (the date and today's summary) beside the title."""
        self.info.setText(text)

    def show_unlocked(self, on: bool) -> None:
        """Show whether Unlock Mode is on."""
        self.unlock.setText(LOCK_TEXT if on else UNLOCK_TEXT)
        self.unlock.setToolTip(
            "Save the layout and use the panels again"
            if on
            else "Move and resize the Tavern's panels"
        )
        set_kind(self.unlock, on=on)
        self.reset.setVisible(on)
