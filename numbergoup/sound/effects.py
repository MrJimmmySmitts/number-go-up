"""The sound effects: what each moment sounds like, built from :mod:`numbergoup.sound.synth`.

Finishing a task is the sound heard most, so it is built in layers and comes in many
versions (:func:`completion`): a snap as the hold fills, a chime pitched up the
combo's scale, a coin clink for each coin, ticks as the XP counts up, then a tail
that grows with the task's rarity, a sting on a critical, and a welcome before the
first task of the day. The desktop's player plays one sound at a time, so each
version is mixed into one file, made the first time it's played. The parts are
kept once made, so a new version takes a moment, not a second.

The other effects (:data:`SOUND_BUILDERS`) are made when a data folder is first used.
"""

from __future__ import annotations

import functools
from collections.abc import Callable

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.sound.packs import split_name, voiced
from numbergoup.sound.synth import (
    METAL,
    PENTATONIC,
    PURE,
    SOFT,
    brass,
    mix,
    noise,
    sweep,
    tone,
)

COMBO_STEPS = len(PENTATONIC)
"""How many steps the combo climbs before it stays at the top."""
MOST_COINS = 8
"""The most coin clinks one completion plays."""

_PREFIX = "done"


def completion(rarity: Rarity, step: int, critical: bool = False, first: bool = False) -> str:
    """Return the name of the sound for finishing a task.

    Args:
        rarity: The task's rarity, which sets the tail and how many coins clink.
        step: How far up the combo this finish is (0 for the first); kept in range.
        critical: Whether it was a critical (a sting, and twice the coins).
        first: Whether it was the first task of the day (a welcome first).
    """
    step = min(max(step, 0), COMBO_STEPS - 1)
    flags = ("-crit" if critical else "") + ("-first" if first else "")
    return f"{_PREFIX}-{rarity.value}-{step}{flags}"


def _parse(name: str) -> tuple[Rarity, int, bool, bool] | None:
    """Return what :func:`completion` was given for ``name``, or ``None`` if it isn't one."""
    parts = name.split("-")
    if len(parts) < 3 or parts[0] != _PREFIX or not parts[2].isdigit():
        return None
    flags = set(parts[3:])
    if not flags <= {"crit", "first"} or len(flags) != len(parts) - 3:
        return None
    try:
        rarity = Rarity(parts[1])
    except ValueError:
        return None
    step = int(parts[2])
    if step >= COMBO_STEPS or name != completion(rarity, step, "crit" in flags, "first" in flags):
        return None
    return rarity, step, "crit" in flags, "first" in flags


# ----- the parts, each made once a run -----


@functools.cache
def _latch() -> list[float]:
    """A short snap: the hold has filled."""
    return mix([(0.0, noise(0.045, volume=0.5, brightness=0.9)), (0.0, _thump())])


@functools.cache
def _thump() -> list[float]:
    return tone(180.0, 0.06, volume=0.5, decay=40, partials=PURE)


@functools.cache
def _chime(step: int) -> list[float]:
    """The completion chord, ``step`` notes up the pentatonic scale."""
    ratio = PENTATONIC[step]
    return mix(
        [
            (0.0, tone(523.25 * ratio, 0.22, volume=0.6, decay=10)),
            (0.075, tone(698.46 * ratio, 0.55, decay=6)),
            (0.075, tone(880.0 * ratio, 0.45, volume=0.5, decay=7)),
            (0.08, tone(2093.0 * ratio, 0.14, volume=0.22, decay=24, partials=PURE)),
        ]
    )


_COIN_NOTES = (2637.0, 2960.0, 3136.0, 3520.0, 2793.8)


@functools.cache
def _coin(index: int) -> list[float]:
    return tone(_COIN_NOTES[index % len(_COIN_NOTES)], 0.18, volume=0.3, decay=22, partials=METAL)


@functools.cache
def _coins(count: int, offset: int) -> list[float]:
    """``count`` coins clinking, a little unevenly; ``offset`` varies which notes."""
    parts = [
        (index * 0.055 + 0.012 * ((index + offset) % 3), _coin(index + offset))
        for index in range(count)
    ]
    return mix(parts)


@functools.cache
def _ticks() -> list[float]:
    """Soft ticks while the XP counts up."""
    return mix(
        [
            (index * 0.035, tone(1800.0 + index * 60, 0.04, volume=0.12, decay=60, partials=PURE))
            for index in range(6)
        ]
    )


@functools.cache
def _shimmer() -> list[float]:
    return mix(
        [
            (index * 0.03, tone(note, 0.3, volume=0.15, decay=10, partials=PURE))
            for index, note in enumerate((2093.0, 2637.0, 3136.0, 4186.0))
        ]
    )


@functools.cache
def _harp() -> list[float]:
    notes = (523.25, 587.33, 659.25, 784.0, 880.0, 1046.5, 1174.7, 1318.5, 1568.0)
    return mix(
        [
            (index * 0.032, tone(note, 0.6, volume=0.3, decay=5, partials=SOFT))
            for index, note in enumerate(notes)
        ]
    )


@functools.cache
def _boom() -> list[float]:
    """A low hit: brass, a deep note and a thud."""
    return mix(
        [
            (0.0, brass(98.0, 0.9, volume=0.35)),
            (0.0, brass(147.0, 0.9, volume=0.25)),
            (0.0, brass(196.0, 0.9, volume=0.2)),
            (0.0, tone(55.0, 0.8, volume=0.9, decay=4, partials=PURE)),
            (0.0, noise(0.4, volume=0.3, brightness=0.08)),
        ]
    )


@functools.cache
def _fanfare() -> list[float]:
    """Three short calls and a long one, over a ringing chord."""
    calls = [(at, brass(392.0, 0.1, volume=0.3)) for at in (0.0, 0.12, 0.24)]
    chord = [(0.36, tone(note, 1.6, volume=0.45, decay=2)) for note in (523.25, 659.25, 784.0)]
    return mix(
        [
            *calls,
            (0.36, brass(523.25, 1.4, volume=0.32)),
            *chord,
            (0.36, tone(1046.5, 1.6, volume=0.35, decay=2)),
            (0.36, tone(65.4, 1.2, volume=0.9, decay=3, partials=PURE)),
            (0.5, _shimmer()),
            (0.8, _shimmer()),
        ]
    )


@functools.cache
def _tail(rarity: Rarity) -> list[float]:
    """What a task's rarity adds after the chime (nothing for a common one)."""
    if rarity is Rarity.UNCOMMON:
        return _shimmer()
    if rarity is Rarity.RARE:
        return _harp()
    if rarity is Rarity.EPIC:
        return mix([(0.0, _boom()), (0.15, _harp())])
    if rarity is Rarity.LEGENDARY:
        return _fanfare()
    return [0.0]


@functools.cache
def _sting() -> list[float]:
    """A critical's bright sting."""
    return mix(
        [
            (0.0, tone(1568.0, 0.4, volume=0.5, decay=8)),
            (0.05, tone(2093.0, 0.6, volume=0.5, decay=6)),
            (0.0, noise(0.2, volume=0.25, brightness=0.95)),
        ]
    )


@functools.cache
def _welcome() -> list[float]:
    """Two warm notes: the tavern opens for the day."""
    return mix(
        [
            (0.0, tone(392.0, 0.6, volume=0.5, decay=4, partials=SOFT)),
            (0.18, tone(587.33, 0.9, volume=0.5, decay=3, partials=SOFT)),
        ]
    )


def _completion(rarity: Rarity, step: int, critical: bool, first: bool) -> list[float]:
    start = 0.3 if first else 0.0
    coins = min(rarity.rank + 1 + (rarity.rank + 1 if critical else 0), MOST_COINS)
    parts = [
        (start, _latch()),
        (start + 0.05, _chime(step)),
        (start + 0.14, _coins(coins, step)),
        (start + 0.25, _ticks()),
        (start + 0.4, _tail(rarity)),
    ]
    if first:
        parts.append((0.0, _welcome()))
    if critical:
        parts.append((start + 0.3, _sting()))
    return mix(parts)


# ----- the other moments -----


def _complete() -> list[float]:
    """The plain completion chime (the settings' sample, and the phone's sound toggle)."""
    return mix([(0.0, _latch()), (0.05, _chime(0))])


def _level_up() -> list[float]:
    notes = [523.25, 659.25, 784.0, 1046.5]
    parts = [
        (index * 0.085, tone(note, 0.3, volume=0.7, decay=8)) for index, note in enumerate(notes)
    ]
    parts += [(0.36, tone(note, 1.05, volume=0.45, decay=3.0)) for note in (*notes, 1318.5)]
    parts += [
        (0.36, tone(2093.0, 0.25, volume=0.2, decay=14, partials=PURE)),
        (0.44, tone(2637.0, 0.25, volume=0.16, decay=14, partials=PURE)),
        (0.4, _coins(5, 0)),
    ]
    return mix(parts)


def _undo() -> list[float]:
    return mix(
        [
            (0.0, tone(659.25, 0.16, volume=0.5, decay=14, partials=SOFT)),
            (0.07, tone(523.25, 0.24, volume=0.5, decay=12, partials=SOFT)),
        ]
    )


def _charge(seconds: float) -> list[float]:
    """A rising 'power-up' sweep lasting ``seconds``."""
    return sweep(280.0, 1100.0, seconds, volume=0.55)


def _board_cleared() -> list[float]:
    """A falling cascade into a big chord, with coins: every task on the board is done."""
    cascade = (2093.0, 1760.0, 1568.0, 1318.5, 1174.7, 1046.5, 880.0, 784.0)
    parts = [
        (index * 0.05, tone(note, 0.3, volume=0.3, decay=12, partials=SOFT))
        for index, note in enumerate(cascade)
    ]
    parts += [
        (0.45, tone(note, 1.8, volume=0.4, decay=1.6))
        for note in (261.63, 329.63, 392.0, 523.25, 659.25)
    ]
    parts += [(0.5, _shimmer()), (0.55, _coins(6, 1))]
    return mix([(0.0, _latch()), *((at + 0.05, sound) for at, sound in parts)])


def _chapter() -> list[float]:
    """A short brass call: a quest's stage (a chapter) or checkpoint is done."""
    return mix(
        [
            (0.0, brass(261.63, 0.25, volume=0.3)),
            (0.18, brass(392.0, 0.25, volume=0.3)),
            (0.36, brass(523.25, 1.0, volume=0.32)),
            (0.36, brass(329.63, 1.0, volume=0.2)),
            (0.36, tone(1046.5, 1.0, volume=0.3, decay=3)),
            (0.5, _coins(3, 2)),
        ]
    )


def _quest_done() -> list[float]:
    """The fanfare and a shower of coins: a whole quest is done."""
    return mix([(0.0, _chapter()), (0.9, _fanfare()), (1.4, _coins(MOST_COINS, 3))])


def _prize_box() -> list[float]:
    """A swell, a pop, then the chime and a harp run: a prize box opens."""
    return mix(
        [
            (0.0, sweep(200.0, 1400.0, 0.9, volume=0.3, shimmer=0.1)),
            (0.0, noise(0.9, volume=0.12, brightness=0.15)),
            (0.92, noise(0.06, volume=0.9, brightness=0.8)),
            (0.95, _chime(2)),
            (1.0, _harp()),
        ]
    )


def _dice() -> list[float]:
    """Dice rattling: the day's challenges are dealt again."""
    hits = (
        (0.0, 0.5), (0.05, 0.8), (0.11, 0.4), (0.15, 0.7), (0.22, 0.6), (0.27, 0.3), (0.33, 0.9)
    )  # fmt: skip
    return mix([(at, noise(0.03, volume=0.7, brightness=bright)) for at, bright in hits])


def _refused() -> list[float]:
    """A dull wooden thunk: that can't be done. Clear, but never harsh."""
    return mix(
        [
            (0.0, tone(110.0, 0.25, volume=0.8, decay=18, partials=SOFT)),
            (0.0, noise(0.08, volume=0.5, brightness=0.1)),
        ]
    )


SOUND_BUILDERS: dict[str, Callable[[], list[float]]] = {
    "complete": _complete,
    "level_up": _level_up,
    "undo": _undo,
    "board_cleared": _board_cleared,
    "chapter": _chapter,
    "quest_done": _quest_done,
    "prize_box": _prize_box,
    "dice": _dice,
    "refused": _refused,
    **{
        f"charge_{rarity.value}": functools.partial(_charge, rarity.hold_ms / 1000)
        for rarity in Rarity
    },
}
"""The effects made ahead, by name."""


def _build(name: str) -> list[float]:
    if name in SOUND_BUILDERS:
        return SOUND_BUILDERS[name]()
    parsed = _parse(name)
    if parsed is None:
        raise KeyError(name)
    return _completion(*parsed)


def build(name: str) -> list[float]:
    """Return the samples for effect ``name``.

    That's one of :data:`SOUND_BUILDERS` or a completion, in a sound pack's voice
    if it names one (``complete@arcane``; see :mod:`numbergoup.sound.packs`).

    Raises:
        KeyError: ``name`` isn't an effect.
    """
    split = split_name(name)
    if split is None:
        raise KeyError(name)
    base, pack = split
    return voiced(_build(base), pack)


def reward_sound(outcome: Outcome, step: int) -> str:
    """Return the sound for what ``outcome`` earned, at combo ``step``.

    Finishing a quest plays its fanfare, a level-up its own, clearing the board its
    cascade, and finishing a quest's stage or checkpoint the chapter's call; a task
    plays its layered completion (:func:`completion`); anything else (a quest step,
    the journal) plays the completion of a common task, still up the combo.
    """
    if outcome.quest_milestone == "quest":
        return "quest_done"
    if outcome.character_level_up:
        return "level_up"
    if outcome.board_cleared:
        return "board_cleared"
    if outcome.quest_milestone in ("stage", "checkpoint"):
        return "chapter"
    return completion(outcome.rarity or Rarity.COMMON, step, outcome.critical, outcome.first_today)


def is_effect(name: str) -> bool:
    """Return whether ``name`` is an effect :func:`build` can make (in any pack)."""
    split = split_name(name)
    if split is None:
        return False
    base = split[0]
    return base in SOUND_BUILDERS or _parse(base) is not None
