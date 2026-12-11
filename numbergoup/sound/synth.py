"""The sound effects' instruments: notes, noise, sweeps and a mixer, in plain Python.

Every effect is made from these at run time, so there are no recordings to ship or
license. A sound is a list of samples from -1 to 1 at :data:`SAMPLE_RATE`. Nothing
here is random: the "noise" comes from a fixed sequence, so an effect is the same
every time it's made, and its file only needs making once.
"""

from __future__ import annotations

import math

SAMPLE_RATE = 22050

Partials = tuple[tuple[float, float], ...]
BELL: Partials = ((1, 1.0), (2, 0.4), (3, 0.15), (4.2, 0.06))
"""A bell's overtones: (multiple of the note, loudness)."""
PURE: Partials = ((1, 1.0),)
SOFT: Partials = ((1, 1.0), (2, 0.2))
METAL: Partials = ((1, 1.0), (2.76, 0.4), (5.4, 0.15))
"""A struck coin's overtones, which aren't whole multiples (that's what makes it clink)."""

PENTATONIC = (1.0, 9 / 8, 5 / 4, 3 / 2, 5 / 3, 2.0, 9 / 4, 5 / 2)
"""A major pentatonic scale from the root up an octave and a third: any step sounds right."""


def tone(
    frequency: float,
    seconds: float,
    *,
    volume: float = 1.0,
    decay: float = 6.0,
    partials: Partials = BELL,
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


def mix(parts: list[tuple[float, list[float]]]) -> list[float]:
    """Lay sounds on a timeline: ``(start_seconds, samples)`` pairs."""
    length = max(int(start * SAMPLE_RATE) + len(samples) for start, samples in parts)
    mixed = [0.0] * length
    for start, samples in parts:
        offset = int(start * SAMPLE_RATE)
        for index, value in enumerate(samples):
            mixed[offset + index] += value
    return mixed


def noise(seconds: float, *, volume: float = 1.0, brightness: float = 0.5) -> list[float]:
    """Return a burst of noise that dies away fast: a snap, a rattle or a thud.

    ``brightness`` from 0 (dull, a thud) to 1 (bright, a click) sets how much the
    noise is smoothed. The noise comes from a fixed sequence (see the module).
    """
    count = max(int(SAMPLE_RATE * seconds), 1)
    smoothing = 1.0 - min(max(brightness, 0.02), 1.0)
    state = 22695477
    last = 0.0
    samples = []
    for index in range(count):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        white = state / 0x3FFFFFFF - 1.0
        last = smoothing * last + (1 - smoothing) * white
        samples.append(volume * last * (1 - index / count) ** 3)
    return samples


def sweep(
    start: float, end: float, seconds: float, *, volume: float = 0.5, shimmer: float = 0.25
) -> list[float]:
    """Return a tone gliding from ``start`` to ``end`` Hz, swelling as it rises."""
    count = int(SAMPLE_RATE * seconds)
    phase = 0.0
    samples = []
    for index in range(count):
        progress = index / count
        frequency = start * (end / start) ** progress
        phase += 2 * math.pi * frequency / SAMPLE_RATE
        envelope = min(index / (SAMPLE_RATE * 0.01), 1.0) * (0.35 + 0.65 * progress)
        wobble = 1 + shimmer * math.sin(2 * math.pi * 28 * index / SAMPLE_RATE)
        value = math.sin(phase) + 0.3 * math.sin(2 * phase) + 0.12 * math.sin(3 * phase)
        samples.append(volume * envelope * wobble * value)
    return samples


def brass(frequency: float, seconds: float, *, volume: float = 0.5) -> list[float]:
    """Return a horn-like note: many overtones that brighten as it starts, then fade."""
    count = int(SAMPLE_RATE * seconds)
    step = 2 * math.pi * frequency / SAMPLE_RATE
    swell = SAMPLE_RATE * 0.04
    samples = []
    for index in range(count):
        attack = min(index / swell, 1.0)
        fade = math.exp(-2.2 * max(index - count * 0.5, 0) / SAMPLE_RATE)
        bright = 0.35 + 0.65 * attack
        value = sum(
            (bright**harmonic) * math.sin(step * harmonic * index) / harmonic
            for harmonic in range(1, 7)
        )
        tail = min((count - index) / (SAMPLE_RATE * 0.02), 1.0)
        samples.append(volume * attack * fade * tail * value * 0.6)
    return samples


def scaled(samples: list[float], gain: float) -> list[float]:
    """Return ``samples`` multiplied by ``gain``."""
    return [value * gain for value in samples]
