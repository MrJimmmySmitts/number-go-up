"""The Town Square's title bar: its name, today's summary, the coin, and the main buttons.

It fits the width it has: when the whole bar doesn't fit, today's summary goes first
(it is in the status line and Records too), then the buttons show only their symbols,
with their names in their tooltips. So a small or scaled screen never has a window
wider than itself.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_L, SPACE_M, SPACE_S, SPACE_XL
from numbergoup.domain.constants import APP_NAME
from numbergoup.square.layout import PanelKind
from numbergoup.ui_qt.pictures import coin_size, with_coins
from numbergoup.ui_qt.square.settings_menu import SettingsButton
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.count_up import CountUp
from numbergoup.ui_qt.widgets.tip import card, item
from numbergoup.wording.coin import coin_text
from numbergoup.wording.item_cards import coin_card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import TitleHost

TITLE = "The Town Square"
UNLOCK_TEXT = "🔓  Unlock Mode"
LOCK_TEXT = "🔒  Lock layout"
SHORT = {
    "◆  Records": "◆",
    "↺  Reset layout": "↺",
    "＋  Add panel": "＋",
    UNLOCK_TEXT: "🔓",
    LOCK_TEXT: "🔒",
    "⚙  Settings  ▾": "⚙ ▾",
    "Mini view": "▣",
}
"""Each button's symbol, shown in place of its name when the bar is short of room."""


def _label(text: str, name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    return label


class TitleBar(QFrame):
    """The Town Square's title and today's summary; Records, Unlock, Settings, Mini view."""

    def __init__(self, host: TitleHost, parent: QWidget | None = None) -> None:
        """Build the bar for ``host``."""
        super().__init__(parent)
        self._host = host
        self.setObjectName("titleBar")
        row = self._row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        row.setSpacing(SPACE_S)

        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(_label(" ".join(APP_NAME.upper()), "kicker"))
        title_row = QHBoxLayout()
        title_row.setSpacing(SPACE_L)
        self.title = _label(TITLE, "squareTitle")
        title_row.addWidget(self.title)
        self.info = _label("", "titleInfo")
        self.compact = False
        self._names: dict[QPushButton, str] = {}
        title_row.addWidget(self.info, alignment=Qt.AlignmentFlag.AlignBottom)
        title_row.addStretch(1)
        names.addLayout(title_row)
        row.addLayout(names, 1)
        self.coin = _label("", "titleCoin")
        self.coin.setTextFormat(Qt.TextFormat.RichText)
        self._coin_count = CountUp(
            self.coin, lambda amount: with_coins(coin_text(amount), coin_size(self.coin))
        )
        row.addWidget(self.coin, alignment=Qt.AlignmentFlag.AlignVCenter)
        row.addSpacing(SPACE_M)

        self.records = self._button("◆  Records", host.open_records)
        self.reset = self._button("↺  Reset layout", self._reset)
        self.add = self._button("＋  Add panel", lambda: None)
        self.add.setToolTip("Put back a panel you took away (each panel shows once)")
        self.add_menu = QMenu(self.add)
        self.add_menu.setToolTipsVisible(True)
        self.add_actions: dict[PanelKind, QAction] = {}
        for kind in PanelKind:
            action = self.add_menu.addAction(kind.label)
            action.triggered.connect(lambda _checked=False, kind=kind: host.add_panel(kind))
            self.add_actions[kind] = action
        self.add_menu.aboutToShow.connect(self.paint_add_menu)
        self.add.setMenu(self.add_menu)
        self.unlock = self._button(UNLOCK_TEXT, lambda: host.set_unlocked(not host.unlocked))
        self.settings = SettingsButton(host)
        self.mini = self._button("Mini view", host.open_mini)
        set_kind(self.mini, accent=True)
        self.buttons = (self.records, self.add, self.reset, self.unlock, self.settings, self.mini)
        for button in self.buttons:
            row.addWidget(button, alignment=Qt.AlignmentFlag.AlignVCenter)
            self._names[button] = button.text()
        self.show_unlocked(host.unlocked)
        # The window's width decides the bar's, not the bar's words: it fits itself.
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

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
        self.info.setToolTip(
            card(
                self._host.colours,
                "Today",
                details=(text,),
                hint="Records has every day's totals.",
            )
        )
        self._fit(self.width())

    def set_coin(self, amount: int) -> None:
        """Show the coin there is to spend, counting up when it grows."""
        self._coin_count.show(amount)
        self.coin.setToolTip(
            item(self._host.colours, replace(coin_card(), title=f"{coin_text(amount)} to spend"))
        )

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Fit the bar to its width: drop the summary, then the buttons' names, if short."""
        super().resizeEvent(event)
        self._fit(event.size().width())

    def needed(self, *, summary: bool, names: bool) -> int:
        """Return the width the bar needs with or without the summary and buttons' names."""
        margins = self._row.contentsMargins()
        spacing = self._row.spacing()
        width = margins.left() + margins.right() + self.title.sizeHint().width()
        if summary and self.info.text():
            width += SPACE_L + self.info.sizeHint().width()
        width += SPACE_M + self.coin.sizeHint().width()
        for button in self.buttons:
            if button.isHidden():
                continue
            metrics = button.fontMetrics()
            padding = button.sizeHint().width() - metrics.horizontalAdvance(button.text())
            text = self._names[button] if names else SHORT[self._names[button]]
            width += spacing + padding + metrics.horizontalAdvance(text)
        return width

    def _fit(self, width: int) -> None:
        self.setMinimumWidth(self.needed(summary=False, names=False))
        summary = width >= self.needed(summary=True, names=True)
        names = summary or width >= self.needed(summary=False, names=True)
        self.info.setVisible(summary)
        compact = not names
        if compact != self.compact:
            self.compact = compact
            for button in self.buttons:
                self._name(button, self._names[button])

    def _name(self, button: QPushButton, name: str) -> None:
        """Label ``button`` ``name``, or its symbol when compact, named by its tooltip then."""
        self._names[button] = name
        button.setText(SHORT[name] if self.compact else name)
        words = name.strip("◆↺＋🔓🔒⚙▾ ")
        named = card(self._host.colours, words)  # the symbol's name, while it shows alone
        if self.compact:
            button.setAccessibleName(words)
            if not button.toolTip():
                button.setToolTip(named)
        elif button.toolTip() == named:
            button.setToolTip("")  # its name is on it again: nothing more to say

    def paint_add_menu(self) -> None:
        """Offer the panels not in the Town Square; those showing are greyed out."""
        shown = {placement.kind for placement in self._host.layout_shown}
        for kind, action in self.add_actions.items():
            placed = kind in shown
            action.setEnabled(not placed)
            action.setToolTip("Already in the Town Square" if placed else f"Put {kind.label} back")

    def show_unlocked(self, on: bool) -> None:
        """Show whether Unlock Mode is on."""
        self._name(self.unlock, LOCK_TEXT if on else UNLOCK_TEXT)
        self.unlock.setToolTip(
            card(
                self._host.colours,
                "Lock" if on else "Unlock Mode",
                details=(
                    "Save the layout and use the panels again"
                    if on
                    else "Move, resize, add and remove the Town Square's panels",
                ),
            )
        )
        set_kind(self.unlock, on=on)
        self.reset.setVisible(on)
        self.add.setVisible(on)
