"""Sound: generated effect WAVs and a small player."""

from __future__ import annotations

import contextlib
import functools
import math
import os
import shutil
import subprocess
import sys
import wave
from array import array
from collections.abc import Callable
from pathlib import Path

if sys.platform == "win32":
    import winsound

from numbergoup.domain import Rarity


SAMPLE_RATE = 22050
SOUND_VERSION = 2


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


def write_wav(path: Path, samples: list[float]) -> None:
    """Save ``samples`` as a 16-bit mono WAV file, normalised to a gentle volume."""
    peak = max((abs(value) for value in samples), default=1.0) or 1.0
    scale = 0.6 * 32767 / peak
    data = array("h", (int(value * scale) for value in samples))
    if sys.byteorder == "big":
        data.byteswap()
    temporary = path.with_suffix(".tmp")
    with wave.open(str(temporary), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(data.tobytes())
    os.replace(temporary, path)


class SoundPlayer:
    """Plays the generated sound effects without blocking the window."""

    def __init__(self, folder: Path, enabled: bool = True) -> None:
        """Make sure the effect files exist in ``folder``."""
        self.enabled = enabled
        self._paths: dict[str, Path] = {}
        self._process: subprocess.Popen[bytes] | None = None
        with contextlib.suppress(OSError):
            folder.mkdir(parents=True, exist_ok=True)
            for name, build in SOUND_BUILDERS.items():
                path = folder / f"{name}-v{SOUND_VERSION}.wav"
                if not path.exists():
                    write_wav(path, build())
                self._paths[name] = path

    def play(self, name: str) -> None:
        """Start playing an effect, cutting off any that is still playing."""
        path = self._paths.get(name)
        if not self.enabled or path is None:
            return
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
                self._process = subprocess.Popen(  # noqa: S603
                    [player, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )

    def stop(self) -> None:
        """Stop whatever is playing (a cancelled charge-up, for example)."""
        with contextlib.suppress(OSError, RuntimeError):
            if sys.platform == "win32":
                winsound.PlaySound(None, 0)
            elif self._process is not None and self._process.poll() is None:
                self._process.terminate()
        self._process = None
