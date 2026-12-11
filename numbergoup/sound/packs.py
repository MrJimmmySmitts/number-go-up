"""Sound packs: the same effects in another voice, won by levelling up.

**Tavern** is the effects as made. The others reshape every effect after it's
made, so each moment keeps its rhythm and only its voice changes:

- **Arcane** (level 5): a ghostly octave above, and echoes trailing off.
- **Forge** (level 10): a fifth lower, ringing on an anvil.
- **Chiptune** (level 15): crushed to the few steps of an old game console.

An effect in a pack is named ``<effect>@<pack>`` (:func:`voiced_name`).
"""

from __future__ import annotations

from enum import Enum

from numbergoup.sound.synth import METAL, SAMPLE_RATE, mix, noise, tone

SEPARATOR = "@"


class Pack(str, Enum):
    """A sound pack: its key."""

    TAVERN = "tavern"
    ARCANE = "arcane"
    FORGE = "forge"
    CHIPTUNE = "chiptune"

    @property
    def label(self) -> str:
        """Return the pack's name as people see it."""
        return self.value.capitalize()

    @property
    def level(self) -> int:
        """Return the character level the pack is won at."""
        return {"tavern": 1, "arcane": 5, "forge": 10, "chiptune": 15}[self.value]

    @property
    def blurb(self) -> str:
        """Return a line on what it sounds like."""
        return {
            "tavern": "Bells, coins and brass: the tavern's own",
            "arcane": "A ghostly octave above, and echoes trailing off",
            "forge": "Lower, and ringing on an anvil",
            "chiptune": "Crushed to the few steps of an old game console",
        }[self.value]


PACK_SETTING = "sound.pack"
"""The stored sound pack: a :class:`Pack` value (stays on the device)."""


def pack_named(value: object) -> Pack:
    """Return the pack a stored setting names, or Tavern for anything else."""
    try:
        return Pack(value)
    except ValueError:
        return Pack.TAVERN


def won(level: int) -> list[Pack]:
    """Return the packs a character at ``level`` has won."""
    return [pack for pack in Pack if level >= pack.level]


def usable(value: object, level: int) -> Pack:
    """Return the pack a stored setting names, if ``level`` has won it; else Tavern."""
    pack = pack_named(value)
    return pack if level >= pack.level else Pack.TAVERN


def won_at(level: int) -> Pack | None:
    """Return the pack won on reaching ``level`` exactly, if one is."""
    return next((pack for pack in Pack if pack.level == level and pack.level > 1), None)


def won_text(level: int) -> str:
    """Return the line saying a pack was won at ``level``, or ``""`` if none was."""
    pack = won_at(level)
    return f"A new sound pack: {pack.label} (Settings ▸ Sound pack)" if pack else ""


def voiced_name(name: str, pack: Pack) -> str:
    """Return the name of effect ``name`` in ``pack`` (Tavern's is the name itself)."""
    return name if pack is Pack.TAVERN else f"{name}{SEPARATOR}{pack.value}"


def split_name(name: str) -> tuple[str, Pack] | None:
    """Return the effect and the pack ``name`` names, or ``None`` if it names no pack."""
    base, separator, key = name.partition(SEPARATOR)
    if not separator:
        return base, Pack.TAVERN
    try:
        pack = Pack(key)
    except ValueError:
        return None
    return (base, pack) if pack is not Pack.TAVERN else None


def _delayed(samples: list[float], seconds: float, gain: float) -> tuple[float, list[float]]:
    return seconds, [value * gain for value in samples]


def _arcane(samples: list[float]) -> list[float]:
    above = samples[::2]
    return mix(
        [
            (0.0, samples),
            _delayed(above, 0.03, 0.45),
            _delayed(samples, 0.13, 0.35),
            _delayed(above, 0.26, 0.2),
            _delayed(samples, 0.39, 0.12),
        ]
    )


def _forge(samples: list[float]) -> list[float]:
    lower = [samples[int(index / 1.5)] for index in range(int(len(samples) * 1.5))]
    anvil = mix(
        [
            (0.0, tone(1250.0, 0.4, volume=0.35, decay=9, partials=METAL)),
            (0.0, noise(0.05, volume=0.4, brightness=0.6)),
        ]
    )
    return mix([(0.0, anvil), (0.02, lower)])


def _chiptune(samples: list[float]) -> list[float]:
    peak = max((abs(value) for value in samples), default=1.0) or 1.0
    steps = 7 / peak
    hold = max(SAMPLE_RATE // 7350, 1)
    crushed = []
    for index in range(0, len(samples), hold):
        level = round(samples[index] * steps) / steps
        crushed += [level] * hold
    return crushed[: len(samples)]


def voiced(samples: list[float], pack: Pack) -> list[float]:
    """Return ``samples`` in ``pack``'s voice."""
    if pack is Pack.ARCANE:
        return _arcane(samples)
    if pack is Pack.FORGE:
        return _forge(samples)
    if pack is Pack.CHIPTUNE:
        return _chiptune(samples)
    return samples
