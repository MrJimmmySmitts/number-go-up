"""The phone app's sound: the open profile's setting, and the top bar's button.

:class:`SoundButton` is the part of the app that turns the sound effects on or
off with the open profile's setting (as on the desktop) and sets their volume.
"""

from __future__ import annotations

import flet as ft

from numbergoup.sound import volume_gain
from numbergoup.ui_mobile.views.app_parts.core import PROBLEMS, AppCore


class SoundButton(AppCore):
    """The phone app's sound setting and button (a part of it)."""

    def _start_sounds(self) -> None:
        """Use the open profile's sound settings."""
        try:
            enabled, volume = self._companion.sound_settings()
        except PROBLEMS:
            enabled, volume = False, 0
        self._sounds.enabled = enabled and volume > 0
        self._output.set_gain(volume_gain(volume))

    def _sound_button(self) -> ft.IconButton:
        on = self._sounds.enabled
        return ft.IconButton(
            ft.Icons.VOLUME_UP if on else ft.Icons.VOLUME_OFF,
            tooltip="Sound on" if on else "Sound off",
            on_click=lambda event: self._toggle_sound(event.control),
        )

    def _toggle_sound(self, button: ft.IconButton) -> None:
        on = not self._sounds.enabled
        if not self.attempt(lambda: self._companion.set_sound(on)):
            return
        self._start_sounds()
        button.icon = ft.Icons.VOLUME_UP if on else ft.Icons.VOLUME_OFF
        button.tooltip = "Sound on" if on else "Sound off"
        self._page.update()
        if on:
            self._sounds.play("complete")
