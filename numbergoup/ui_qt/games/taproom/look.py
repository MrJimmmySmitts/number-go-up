"""How the Taproom looks and reads: icons and the words for coin and takings."""

from __future__ import annotations

from datetime import timedelta

from numbergoup.games.taproom import Room
from numbergoup.service.taproom import TaproomState

COIN = "\N{COIN}"
ROOM_ICONS = {
    Room.GARDEN: "\N{HERB}",
    Room.FORGE: "\N{HAMMER AND PICK}",
    Room.LIBRARY: "\N{BOOKS}",
    Room.OBSERVATORY: "\N{TELESCOPE}",
    Room.HEARTH: "\N{FIRE}",
    Room.BOARD: "\N{WORLD MAP}",
}
TAVERN_ICON = "\N{BEER MUG}"
FITTINGS = "\N{NUT AND BOLT}"
BLUEPRINTS = "\N{SCROLL}"
TROPHIES = "\N{TROPHY}"
WARMTH = "\N{FIRE}"


def coin_text(amount: int) -> str:
    """Return an amount of coin, such as ``🪙 1,250``."""
    return f"{COIN} {amount:,}"


def fittings_text(amount: int) -> str:
    """Return a number of fittings, such as ``🔩 12 fittings``."""
    return f"{FITTINGS} {amount:,} fitting{'' if amount == 1 else 's'}"


def blueprints_text(amount: int) -> str:
    """Return a number of blueprints, such as ``📜 3 blueprints``."""
    return f"{BLUEPRINTS} {amount:,} blueprint{'' if amount == 1 else 's'}"


def trophies_text(amount: int) -> str:
    """Return a number of trophies, such as ``🏆 4 trophies``."""
    return f"{TROPHIES} {amount:,} troph{'y' if amount == 1 else 'ies'}"


def warmth_text(amount: int) -> str:
    """Return an amount of warmth, such as ``🔥 12 warmth``."""
    return f"{WARMTH} {amount:,} warmth"


def duration_text(span: timedelta) -> str:
    """Return a short duration, such as ``3h 20m`` or ``12m``."""
    minutes = max(int(span.total_seconds() // 60), 0)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def rate_text(state: TaproomState) -> str:
    """Return the takings rate, such as ``2.2 coin an hour (kitchen +10%)``."""
    rate = f"{state.rate:.3g} coin an hour"
    if state.kitchen_bonus:
        return f"{rate} (kitchen +{state.kitchen_bonus:.0%})"
    return rate


def blessing_text(state: TaproomState) -> str:
    """Return what the charted constellations add, such as ``+1 coin an hour, 2 more hours``.

    It's empty until a constellation is charted in the Observatory.
    """
    parts = []
    if state.blessing_rate:
        parts.append(f"+{state.blessing_rate:g} coin an hour")
    if state.blessing_hours:
        parts.append(f"{state.blessing_hours} more hour{'' if state.blessing_hours == 1 else 's'}")
    return ", ".join(parts)


def takings_text(state: TaproomState) -> str:
    """Return what's waiting and when it's full."""
    if state.waiting >= state.cap:
        return f"{coin_text(state.waiting)} waiting · full, so collect to keep earning"
    return f"{coin_text(state.waiting)} waiting · full in {duration_text(state.full_in)}"


def tier_text(state: TaproomState) -> str:
    """Return the Tavern's tier and what the next one needs."""
    upcoming = state.tier.next
    now = f"{state.tier.label} (takings ×{state.tier.multiplier:g})"
    if upcoming is None:
        return now
    return f"{now} · {upcoming.label} at character level {upcoming.level}"
