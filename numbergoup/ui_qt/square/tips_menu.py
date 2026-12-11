"""The Settings menu's Tooltips choice: Full, Useful only or Off (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from numbergoup.ui_qt import tips
from numbergoup.wording.tips import TIP_HINTS, TIPS_SETTING, TipLevel

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import SettingsHost


class TipsMenu:
    """A "Tooltips" submenu with one checked level, added to a menu."""

    def __init__(self, host: SettingsHost, menu: QMenu) -> None:
        """Add the submenu to ``menu``, showing the level in use."""
        self._host = host
        self.menu = menu.addMenu("💬  Tooltips")
        group = QActionGroup(self.menu)
        group.setExclusive(True)
        self.actions: dict[TipLevel, QAction] = {}
        for choice in TipLevel:
            action = self.menu.addAction(choice.label)
            action.setCheckable(True)
            action.setChecked(choice is tips.level())
            action.setToolTip(TIP_HINTS[choice])
            action.setStatusTip(TIP_HINTS[choice])
            action.triggered.connect(lambda _checked=False, c=choice: self.choose(c))
            group.addAction(action)
            self.actions[choice] = action
        self.menu.setToolTipsVisible(True)

    def choose(self, choice: TipLevel) -> None:
        """Show tooltips at ``choice`` from now on, and keep it for this device."""
        tips.set_level(choice)
        self._host.call(self._host.book.set_setting, TIPS_SETTING, choice.value)
        self.actions[choice].setChecked(True)
