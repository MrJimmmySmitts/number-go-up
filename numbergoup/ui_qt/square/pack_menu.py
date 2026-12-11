"""The Settings menu's Sound pack choice: the packs won so far, and those still to win (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from numbergoup.sound.packs import PACK_SETTING, Pack

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import SettingsHost


class PackMenu:
    """A "Sound pack" submenu with one checked pack; packs not yet won are shown locked."""

    def __init__(self, host: SettingsHost, menu: QMenu) -> None:
        """Add the submenu to ``menu``, showing the pack in use."""
        self._host = host
        self.menu = menu.addMenu("🎵  Sound pack")
        group = QActionGroup(self.menu)
        group.setExclusive(True)
        self.actions: dict[Pack, QAction] = {}
        for pack in Pack:
            action = self.menu.addAction(pack.label)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, p=pack: self.choose(p))
            group.addAction(action)
            self.actions[pack] = action
        self.menu.setToolTipsVisible(True)
        self.menu.aboutToShow.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        """Lock the packs the character hasn't won yet, and check the one in use."""
        level = self._host.book.progress.character().level
        for pack, action in self.actions.items():
            won = level >= pack.level
            action.setEnabled(won)
            action.setText(pack.label if won else f"🔒  {pack.label}  ·  level {pack.level}")
            hint = pack.blurb if won else f"{pack.blurb}. Won at level {pack.level}."
            action.setToolTip(hint)
            action.setStatusTip(hint)
            action.setChecked(pack is self._host.sounds.pack)

    def choose(self, pack: Pack) -> None:
        """Play every effect in ``pack`` from now on, keep it on this device, and play a sample."""
        self._host.sounds.pack = pack
        self._host.call(self._host.book.set_setting, PACK_SETTING, pack.value)
        self.actions[pack].setChecked(True)
        self._host.sounds.play("complete")
