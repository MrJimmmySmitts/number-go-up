"""The Settings menu's choice of Magical Locks' controls: Standard or Hold to open (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from numbergoup.shelf.locks_controls import CONTROLS_SETTING, LocksControls, controls_named

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import SettingsHost


class ControlsMenu:
    """A "Magical Locks controls" submenu with one checked choice, added to a menu."""

    def __init__(self, host: SettingsHost, menu: QMenu) -> None:
        """Add the submenu to ``menu``, showing the controls in use."""
        self._host = host
        self.menu = menu.addMenu("🔐  Magical Locks controls")
        group = QActionGroup(self.menu)
        group.setExclusive(True)
        now = controls_named(host.book.setting(CONTROLS_SETTING, ""))
        self.actions: dict[LocksControls, QAction] = {}
        for choice in LocksControls:
            hint = choice.hint(touch=False)
            action = self.menu.addAction(choice.label)
            action.setCheckable(True)
            action.setChecked(choice is now)
            action.setToolTip(hint)
            action.setStatusTip(hint)
            action.triggered.connect(lambda _checked=False, c=choice: self.choose(c))
            group.addAction(action)
            self.actions[choice] = action
        self.menu.setToolTipsVisible(True)

    def choose(self, choice: LocksControls) -> None:
        """Play with ``choice`` from now on, a lock already open too; keep it for this device."""
        self._host.call(self._host.book.set_setting, CONTROLS_SETTING, choice.value)
        self.actions[choice].setChecked(True)
        self._host.locks_controls_changed()
        self._host.say(f"Magical Locks: {choice.hint(touch=False)}.")
