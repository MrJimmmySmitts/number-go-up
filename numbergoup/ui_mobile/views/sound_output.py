"""Playing the sound effects on the phone, through Flet's audio service.

A :class:`~numbergoup.sound.SoundPlayer` picks the WAV for each effect, as on
the desktop; :class:`FletOutput` plays it. Flet registers an ``Audio`` with the
page only when it's made while Flet is handling that page (as in ``main``, or a
tap's handler), so every effect made ahead gets its ``Audio`` up front, when the
app starts, and a charge-up starts the moment a task is pressed. A completion's
sound is made when it's first played, in the tap that finished the task, and gets
its ``Audio`` then. The volume is the ``Audio``'s own,
so the player always asks for the full-volume files.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterable
from pathlib import Path

import flet as ft
import flet_audio as fta


class FletOutput:
    """A :class:`~numbergoup.sound.SoundOutput` for a Flet page."""

    def __init__(self, page: ft.Page, paths: Iterable[Path]) -> None:
        """Get ``paths`` ready to play on ``page`` (call while Flet is handling the page)."""
        self._page = page
        self._audio: dict[Path, fta.Audio] = {}  # kept: Flet drops services nothing refers to
        self._playing: fta.Audio | None = None
        self._gain = 1.0
        for path in paths:
            with contextlib.suppress(OSError):
                self._audio[path] = fta.Audio(src=path.read_bytes())

    def set_gain(self, gain: float) -> None:
        """Play at ``gain``, from 0 (silent) to 1 (as generated)."""
        self._gain = min(max(gain, 0.0), 1.0)

    def play(self, path: Path) -> None:
        """Play the loaded sound from ``path``, stopping anything already playing."""
        self.stop()
        audio = self._audio.get(path)
        if audio is None:
            # A completion's sound is made the first time it's played, after the
            # page loaded the others: load it now.
            with contextlib.suppress(OSError):
                audio = self._audio[path] = fta.Audio(src=path.read_bytes())
        if audio is None:
            return
        self._playing = audio
        with contextlib.suppress(RuntimeError):
            if audio.volume != self._gain:
                audio.volume = self._gain
                audio.update()
            self._page.run_task(audio.play)

    def stop(self) -> None:
        """Stop whatever is playing."""
        audio, self._playing = self._playing, None
        if audio is not None:
            with contextlib.suppress(RuntimeError):
                self._page.run_task(audio.pause)
