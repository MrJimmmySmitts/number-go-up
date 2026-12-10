"""The title bar's Settings button: sound, light or dark, a phone, the full version, About."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QWidget,
    QWidgetAction,
)

from numbergoup.design import SPACE_L, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.domain.about import about_lines, title_text
from numbergoup.domain.constants import APP_NAME
from numbergoup.palette import is_light
from numbergoup.sound import MAX_VOLUME, VOLUME_STEP, clamp_volume
from numbergoup.ui_qt.square.music_controls import MusicControls
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import SettingsHost

SOUND_SETTING = "sound"
VOLUME_SETTING = "sound.volume"


class SettingsButton(QPushButton):
    """A "Settings" button whose menu holds the profile's options."""

    def __init__(self, host: SettingsHost, parent: QWidget | None = None) -> None:
        """Build the button and its menu for ``host``."""
        super().__init__("⚙  Settings  ▾", parent)
        self._host = host
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        set_kind(self, kind="bar")
        menu = QMenu(self)

        self.sound_action = QAction("", menu)
        self.sound_action.triggered.connect(self.toggle_sound)
        menu.addAction(self.sound_action)

        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(SPACE_XL, SPACE_XS, SPACE_L, SPACE_S)
        line.setSpacing(SPACE_S)
        label = QLabel("Volume")
        label.setObjectName("small")
        line.addWidget(label)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, MAX_VOLUME)
        self.volume.setSingleStep(VOLUME_STEP)
        self.volume.setPageStep(VOLUME_STEP * 2)
        self.volume.setFixedWidth(140)
        self.volume.setValue(host.sounds.volume)
        self.volume.setToolTip("Volume")
        self.volume.sliderReleased.connect(lambda: self.set_volume(self.volume.value()))
        self.volume.valueChanged.connect(self._volume_moved)
        line.addWidget(self.volume)
        slider = QWidgetAction(menu)
        slider.setDefaultWidget(row)
        menu.addAction(slider)
        self.music = MusicControls(host, menu)
        menu.addSeparator()

        dark = not is_light(host.colours)
        self.theme_action = menu.addAction("☀  Light mode" if dark else "☾  Dark mode")
        self.theme_action.triggered.connect(lambda _checked=False: host.toggle_theme())
        self.theme_window_action = menu.addAction("🎨  Theme…")
        self.theme_window_action.triggered.connect(lambda _checked=False: host.open_theme())
        self.link_action: QAction | None = None
        if host.can_link:
            self.link_action = menu.addAction("Link a phone…")
            self.link_action.triggered.connect(lambda _checked=False: host.open_link())
        menu.addSeparator()
        self.licence_action = menu.addAction("★  Full version…")
        self.licence_action.triggered.connect(lambda _checked=False: host.open_licence())
        self.about_action = menu.addAction(f"About {APP_NAME}…")
        self.about_action.triggered.connect(lambda _checked=False: self.show_about())
        self.setMenu(menu)
        self._paint()

    def show_about(self) -> None:
        """Show the version, the maker, the licence and the privacy promise."""
        body = "".join(f"<p>{line}</p>" for line in about_lines())
        QMessageBox.about(self.window(), f"About {APP_NAME}", f"<h3>{title_text()}</h3>{body}")

    def toggle_sound(self) -> None:
        """Turn sound off, or back on (at half volume if it was at 0)."""
        sounds = self._host.sounds
        on = sounds.enabled and sounds.volume > 0
        sounds.enabled = not on
        self._host.call(self._host.book.set_setting, SOUND_SETTING, sounds.enabled)
        if sounds.enabled and sounds.volume == 0:
            sounds.volume = MAX_VOLUME // 2
            self._host.call(self._host.book.set_setting, VOLUME_SETTING, sounds.volume)
            self.volume.setValue(sounds.volume)
        self._paint()
        if sounds.enabled:
            sounds.play("complete")

    def _volume_moved(self, value: int) -> None:
        if not self.volume.isSliderDown():  # keys, wheel or a click on the track
            self.set_volume(value)

    def set_volume(self, value: int) -> None:
        """Store the slider's volume; moving it also switches sound back on."""
        sounds = self._host.sounds
        volume = clamp_volume(value)
        if volume != value:
            self.volume.blockSignals(True)
            self.volume.setValue(volume)
            self.volume.blockSignals(False)
        if volume == sounds.volume and sounds.enabled:
            return
        sounds.volume = volume
        self._host.call(self._host.book.set_setting, VOLUME_SETTING, volume)
        if volume > 0 and not sounds.enabled:
            sounds.enabled = True
            self._host.call(self._host.book.set_setting, SOUND_SETTING, True)
        self._paint()
        self._host.say(f"Volume {volume}%")
        sounds.play("complete")

    @property
    def sound_on(self) -> bool:
        """Return whether sound is on (enabled, and not at 0)."""
        return self._host.sounds.enabled and self._host.sounds.volume > 0

    def _paint(self) -> None:
        on = self.sound_on
        self.sound_action.setText("♪  Sound on" if on else "♪  Sound off")
        self.sound_action.setToolTip("Click to mute" if on else "Click to turn sound on")
        set_kind(self.volume, muted=not on)
