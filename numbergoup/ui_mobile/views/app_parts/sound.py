"""The phone app's sound: the open profile's setting, and the top bar's button.

:class:`SoundButton` is the part of the app that turns the sound effects on or
off with the open profile's setting (as on the desktop) and sets their volume. A long
press moves on to the next sound pack the character has won.
"""

from __future__ import annotations

import flet as ft

from numbergoup.sound import volume_gain
from numbergoup.sound.packs import Pack
from numbergoup.ui_mobile.views.app_parts.core import PROBLEMS, AppCore


class SoundButton(AppCore):
    """The phone app's sound setting and button (a part of it)."""

    def _start_sounds(self) -> None:
        """Use the open profile's sound settings."""
        try:
            enabled, volume = self._companion.sound_settings()
            self._sounds.pack = self._companion.sound_pack()
        except PROBLEMS:
            enabled, volume = False, 0
        self._sounds.enabled = enabled and volume > 0
        self._output.set_gain(volume_gain(volume))

    def _sound_button(self) -> ft.IconButton:
        on = self._sounds.enabled
        return ft.IconButton(
            ft.Icons.VOLUME_UP if on else ft.Icons.VOLUME_OFF,
            tooltip=self._sound_tip(on),
            on_click=lambda event: self._toggle_sound(event.control),
            on_long_press=lambda event: self._next_pack(event.control),
        )

    def _sound_tip(self, on: bool) -> str:
        state = "Sound on" if on else "Sound off"
        return f"{state} · {self._sounds.pack.label} pack (long-press for the next)"

    def _next_pack(self, button: ft.IconButton) -> None:
        """Move on to the next sound pack won, say which, and play a sample of it."""
        packs: list[Pack] = []
        if not self.attempt(lambda: packs.append(self._companion.next_sound_pack())):
            return
        self._sounds.pack = packs[0]
        button.tooltip = self._sound_tip(self._sounds.enabled)
        self.toast(f"🎵 {packs[0].label}: {packs[0].blurb}")
        self._sounds.play("complete")

    def _toggle_sound(self, button: ft.IconButton) -> None:
        on = not self._sounds.enabled
        if not self.attempt(lambda: self._companion.set_sound(on)):
            return
        self._start_sounds()
        button.icon = ft.Icons.VOLUME_UP if on else ft.Icons.VOLUME_OFF
        button.tooltip = self._sound_tip(on)
        self._page.update()
        if on:
            self._sounds.play("complete")
