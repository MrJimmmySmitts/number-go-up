"""Sound: generated effect WAVs and a small player.

:class:`SoundPlayer` picks the file to play; a :class:`SoundOutput` plays it.
The desktop's output (:class:`DesktopOutput`) uses ``winsound`` or a command-line
player; the phone passes its own, built on Flet's audio.
"""

from __future__ import annotations

import contextlib
import functools
import io
import math
import os
import shutil
import subprocess
import sys
import wave
from array import array
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

if sys.platform == "win32":
    import winsound

from numbergoup.domain.rarity import Rarity

SAMPLE_RATE = 22050
SOUND_VERSION = 2
SILENT_ENV = "NUMBERGOUP_SILENT"
MAX_VOLUME = 100
VOLUME_STEP = 5


def _tone(
    frequency: float,
    seconds: float,
    *,
    volume: float = 1.0,
    decay: float = 6.0,
    partials: tuple[tuple[float, float], ...] = ((1, 1.0), (2, 0.4), (3, 0.15), (4.2, 0.06)),
) -> list[float]:
    """Return a bell-like note: a quick attack then an exponential fade."""
    count = int(SAMPLE_RATE * seconds)
    attack = max(int(SAMPLE_RATE * 0.004), 1)
    tail = min(int(SAMPLE_RATE * 0.02), count)
    step = 2 * math.pi / SAMPLE_RATE
    samples = []
    for index in range(count):
        envelope = math.exp(-decay * index / SAMPLE_RATE) * min(index / attack, 1.0)
        if index > count - tail:
            envelope *= (count - index) / tail
        value = sum(
            amount * math.sin(step * frequency * multiple * index) for multiple, amount in partials
        )
        samples.append(volume * envelope * value)
    return samples


def _mix(parts: list[tuple[float, list[float]]]) -> list[float]:
    """Lay notes on a timeline: ``(start_seconds, samples)`` pairs."""
    length = max(int(start * SAMPLE_RATE) + len(samples) for start, samples in parts)
    mixed = [0.0] * length
    for start, samples in parts:
        offset = int(start * SAMPLE_RATE)
        for index, value in enumerate(samples):
            mixed[offset + index] += value
    return mixed


def _complete_sound() -> list[float]:
    return _mix(
        [
            (0.0, _tone(784.0, 0.22, volume=0.6, decay=10)),
            (0.075, _tone(1046.5, 0.55, decay=6)),
            (0.075, _tone(1318.5, 0.45, volume=0.5, decay=7)),
            (0.08, _tone(3136.0, 0.14, volume=0.22, decay=24, partials=((1, 1.0),))),
        ]
    )


def _level_up_sound() -> list[float]:
    notes = [523.25, 659.25, 784.0, 1046.5]
    parts = [
        (index * 0.085, _tone(note, 0.3, volume=0.7, decay=8)) for index, note in enumerate(notes)
    ]
    parts += [(0.36, _tone(note, 1.05, volume=0.45, decay=3.0)) for note in (*notes, 1318.5)]
    parts += [
        (0.36, _tone(2093.0, 0.25, volume=0.2, decay=14, partials=((1, 1.0),))),
        (0.44, _tone(2637.0, 0.25, volume=0.16, decay=14, partials=((1, 1.0),))),
    ]
    return _mix(parts)


def _undo_sound() -> list[float]:
    soft = ((1, 1.0), (2, 0.2))
    return _mix(
        [
            (0.0, _tone(659.25, 0.16, volume=0.5, decay=14, partials=soft)),
            (0.07, _tone(523.25, 0.24, volume=0.5, decay=12, partials=soft)),
        ]
    )


def _charge_sound(seconds: float) -> list[float]:
    """Return a rising 'power-up' sweep lasting ``seconds``."""
    count = int(SAMPLE_RATE * seconds)
    start, end = 280.0, 1100.0
    phase = 0.0
    samples = []
    for index in range(count):
        progress = index / count
        frequency = start * (end / start) ** progress
        phase += 2 * math.pi * frequency / SAMPLE_RATE
        envelope = min(index / (SAMPLE_RATE * 0.01), 1.0) * (0.35 + 0.65 * progress)
        shimmer = 1 + 0.25 * math.sin(2 * math.pi * 28 * index / SAMPLE_RATE)
        value = math.sin(phase) + 0.3 * math.sin(2 * phase) + 0.12 * math.sin(3 * phase)
        samples.append(envelope * shimmer * value * 0.55)
    return samples


SOUND_BUILDERS: dict[str, Callable[[], list[float]]] = {
    "complete": _complete_sound,
    "level_up": _level_up_sound,
    "undo": _undo_sound,
    **{
        f"charge_{rarity.value}": functools.partial(_charge_sound, rarity.hold_ms / 1000)
        for rarity in Rarity
    },
}


def wav_bytes(samples: list[float]) -> bytes:
    """Return ``samples`` as a 16-bit mono WAV file, normalised to a gentle volume."""
    peak = max((abs(value) for value in samples), default=1.0) or 1.0
    scale = 0.6 * 32767 / peak
    data = array("h", (int(value * scale) for value in samples))
    if sys.byteorder == "big":
        data.byteswap()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(data.tobytes())
    return buffer.getvalue()


@functools.cache
def effect_wav(name: str) -> bytes:
    """Return effect ``name``'s WAV file, generated once a run.

    Making the notes is slow in pure Python, and every new data folder needs the
    files (each test makes one), so the bytes are kept for the next folder.
    """
    return wav_bytes(SOUND_BUILDERS[name]())


def write_wav(path: Path, data: bytes) -> None:
    """Save a WAV file's ``data`` at ``path``, replacing it in one step."""
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def clamp_volume(value: object) -> int:
    """Return ``value`` as a volume from 0 to 100 in steps of :data:`VOLUME_STEP`."""
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return MAX_VOLUME
    if not math.isfinite(number):
        return MAX_VOLUME
    stepped = round(number / VOLUME_STEP) * VOLUME_STEP
    return int(min(max(stepped, 0), MAX_VOLUME))


def volume_gain(volume: int) -> float:
    """Return the sample multiplier for ``volume``; squared, so the slider feels even."""
    return (clamp_volume(volume) / MAX_VOLUME) ** 2


def write_scaled_wav(source: Path, target: Path, gain: float) -> None:
    """Save a copy of the 16-bit WAV ``source`` with every sample multiplied by ``gain``."""
    with wave.open(str(source), "rb") as stream:
        params = stream.getparams()
        frames = stream.readframes(stream.getnframes())
    data = array("h")
    data.frombytes(frames)
    if sys.byteorder == "big":
        data.byteswap()
    scaled = array("h", (int(value * gain) for value in data))
    if sys.byteorder == "big":
        scaled.byteswap()
    temporary = target.with_suffix(".tmp")
    with wave.open(str(temporary), "wb") as stream:
        stream.setparams(params)
        stream.writeframes(scaled.tobytes())
    os.replace(temporary, target)


class SoundOutput(Protocol):
    """Something that plays a WAV file without waiting for it."""

    def play(self, path: Path) -> None:
        """Start playing ``path``, cutting off anything still playing."""
        ...

    def stop(self) -> None:
        """Stop whatever is playing."""
        ...


class DesktopOutput:
    """Plays WAVs with ``winsound`` on Windows, else ``afplay``, ``paplay`` or ``aplay``."""

    def __init__(self) -> None:
        """Start with nothing playing."""
        self._process: subprocess.Popen[bytes] | None = None

    def play(self, path: Path) -> None:
        """Play the sound file at ``path``, stopping anything already playing."""
        self.stop()
        with contextlib.suppress(OSError, RuntimeError):
            if sys.platform == "win32":
                winsound.PlaySound(
                    str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                )
                return
            player = shutil.which("afplay" if sys.platform == "darwin" else "paplay") or (
                shutil.which("aplay")
            )
            if player:
                # Fixed program and a path we generated ourselves; no shell involved.
                self._process = subprocess.Popen(  # noqa: S603 - a fixed player program, no shell, our own file
                    [player, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )

    def stop(self) -> None:
        """Stop whatever is playing."""
        with contextlib.suppress(OSError, RuntimeError):
            if sys.platform == "win32":
                winsound.PlaySound(None, 0)
            elif self._process is not None and self._process.poll() is None:
                self._process.terminate()
        self._process = None


class SoundPlayer:
    """Plays the generated sound effects without blocking the window.

    The desktop's players (``winsound`` on Windows) have no volume control, so
    below full volume each effect plays from a quieter copy of its WAV file,
    written the first time it's needed at that volume.
    """

    def __init__(
        self,
        folder: Path,
        enabled: bool = True,
        volume: object = MAX_VOLUME,
        output: SoundOutput | None = None,
    ) -> None:
        """Make sure the effect files exist in ``folder``; play them through ``output``."""
        self.enabled = enabled
        self._volume = clamp_volume(volume)
        self._folder = folder
        self._paths: dict[str, Path] = {}
        self._output: SoundOutput = output if output is not None else DesktopOutput()
        with contextlib.suppress(OSError):
            folder.mkdir(parents=True, exist_ok=True)
            for name in SOUND_BUILDERS:
                path = folder / f"{name}-v{SOUND_VERSION}.wav"
                if not path.exists():
                    write_wav(path, effect_wav(name))
                self._paths[name] = path

    @property
    def volume(self) -> int:
        """Return the volume, 0 (silent) to 100 (the effects as generated)."""
        return self._volume

    @volume.setter
    def volume(self, value: object) -> None:
        self._volume = clamp_volume(value)

    @property
    def output(self) -> SoundOutput:
        """Return what plays the files."""
        return self._output

    @output.setter
    def output(self, output: SoundOutput) -> None:
        self._output.stop()
        self._output = output

    def path_for(self, name: str) -> Path | None:
        """Return the file to play for effect ``name`` at the current volume."""
        base = self._paths.get(name)
        if base is None or self._volume >= MAX_VOLUME:
            return base
        target = self._folder / f"{base.stem}-vol{self._volume:03d}.wav"
        if not target.exists():
            write_scaled_wav(base, target, volume_gain(self._volume))
            for old in self._folder.glob(f"{base.stem}-vol*.wav"):
                if old != target:
                    with contextlib.suppress(OSError):
                        old.unlink()
        return target

    def files(self) -> list[Path]:
        """Return the file each effect plays at the current volume (to load ahead)."""
        found = []
        for name in self._paths:
            with contextlib.suppress(OSError, wave.Error, EOFError):
                path = self.path_for(name)
                if path is not None:
                    found.append(path)
        return found

    def play(self, name: str) -> None:
        """Start playing an effect, cutting off any that is still playing.

        Nothing plays while the ``NUMBERGOUP_SILENT`` environment variable is set
        (the tests and smoke tools set it).
        """
        if not self.enabled or self._volume == 0 or os.environ.get(SILENT_ENV):
            return
        try:
            path = self.path_for(name)
        except (OSError, wave.Error, EOFError):
            path = self._paths.get(name)
        if path is None:
            return
        self._output.play(path)

    def stop(self) -> None:
        """Stop whatever is playing (a cancelled charge-up, for example)."""
        self._output.stop()
