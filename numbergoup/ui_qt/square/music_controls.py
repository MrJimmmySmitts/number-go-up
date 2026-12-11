"""The Settings menu's music controls: the town theme on or off, and its own volume (Qt)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QSlider, QWidget, QWidgetAction

from numbergoup.design import SPACE_L, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.sound import MAX_VOLUME, VOLUME_STEP, clamp_volume
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import SettingsHost

MUSIC_SETTING = "music"
MUSIC_VOLUME_SETTING = "music.volume"


class MusicControls:
    """A "Music on/off" entry and a volume slider, added to a menu."""

    def __init__(self, host: SettingsHost, menu: QMenu) -> None:
        """Add the controls to ``menu``."""
        self._host = host
        self.action = QAction("", menu)
        self.action.triggered.connect(lambda _checked=False: self.toggle())
        menu.addAction(self.action)
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(SPACE_XL, SPACE_XS, SPACE_L, SPACE_S)
        line.setSpacing(SPACE_S)
        label = QLabel("Music")
        label.setObjectName("small")
        line.addWidget(label)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, MAX_VOLUME)
        self.volume.setSingleStep(VOLUME_STEP)
        self.volume.setPageStep(VOLUME_STEP * 2)
        self.volume.setFixedWidth(140)
        self.volume.setValue(host.music.volume)
        self.volume.setToolTip(
            card(host.colours, "Music volume", details=("It stays quiet, even at the top",))
        )
        self.volume.sliderReleased.connect(lambda: self.set_volume(self.volume.value()))
        self.volume.valueChanged.connect(self._moved)
        line.addWidget(self.volume)
        slider = QWidgetAction(menu)
        slider.setDefaultWidget(row)
        menu.addAction(slider)
        self.paint()

    @property
    def on(self) -> bool:
        """Return whether the music is on (switched on, and not at 0)."""
        return self._host.music.enabled and self._host.music.volume > 0

    def toggle(self) -> None:
        """Switch the music off, or back on (at the quiet default if it was at 0)."""
        music = self._host.music
        turning_on = not self.on
        if turning_on and music.volume == 0:
            self.set_volume(MAX_VOLUME // 4)
        music.set_enabled(turning_on)
        self._host.call(self._host.book.set_setting, MUSIC_SETTING, turning_on)
        self.paint()

    def _moved(self, value: int) -> None:
        if not self.volume.isSliderDown():  # keys, wheel or a click on the track
            self.set_volume(value)

    def set_volume(self, value: int) -> None:
        """Store the music's volume; moving it above 0 also switches the music on."""
        music = self._host.music
        volume = clamp_volume(value)
        if volume != self.volume.value():
            self.volume.blockSignals(True)
            self.volume.setValue(volume)
            self.volume.blockSignals(False)
        if volume > 0 and not music.enabled:
            music.set_enabled(True)
            self._host.call(self._host.book.set_setting, MUSIC_SETTING, True)
        music.set_volume(volume)
        self._host.call(self._host.book.set_setting, MUSIC_VOLUME_SETTING, volume)
        self.paint()

    def paint(self) -> None:
        """Show whether the music is on."""
        on = self.on
        self.action.setText("♫  Music on" if on else "♫  Music off")
        set_kind(self.volume, muted=not on)
