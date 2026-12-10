"""The Settings menu's Animations choice: Full, Reduced or Off (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from numbergoup.motion import MOTION_SETTING, Motion
from numbergoup.ui_qt import motion

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import SettingsHost

HINTS = {
    Motion.FULL: "Every animation",
    Motion.REDUCED: "Nothing moves across the screen; colour changes stay",
    Motion.OFF: "No animations at all",
}


class MotionMenu:
    """An "Animations" submenu with one checked level, added to a menu."""

    def __init__(self, host: SettingsHost, menu: QMenu) -> None:
        """Add the submenu to ``menu``, showing the level in use."""
        self._host = host
        self.menu = menu.addMenu("✦  Animations")
        group = QActionGroup(self.menu)
        group.setExclusive(True)
        self.actions: dict[Motion, QAction] = {}
        for choice in Motion:
            action = self.menu.addAction(choice.label)
            action.setCheckable(True)
            action.setChecked(choice is motion.level())
            action.setToolTip(HINTS[choice])
            action.setStatusTip(HINTS[choice])
            action.triggered.connect(lambda _checked=False, c=choice: self.choose(c))
            group.addAction(action)
            self.actions[choice] = action
        self.menu.setToolTipsVisible(True)

    def choose(self, choice: Motion) -> None:
        """Animate at ``choice`` from now on, and keep it for this device."""
        motion.set_level(choice)
        self._host.call(self._host.book.set_setting, MOTION_SETTING, choice.value)
        self.actions[choice].setChecked(True)
