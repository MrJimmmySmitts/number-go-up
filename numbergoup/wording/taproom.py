"""How the Taproom looks and reads: icons and the words for coin, takings and the games."""

from __future__ import annotations

from datetime import timedelta

from numbergoup.games.cabinets import Cabinet
from numbergoup.service.taproom import TaproomState

COIN = "\N{COIN}"
GAME_ICONS = {
    Cabinet.SNAKE: "🐍",
    Cabinet.MINES: "💣",
    Cabinet.BRICKS: "🧱",
    Cabinet.PINBALL: "🪐",
    Cabinet.SHED: "🪴",
    Cabinet.STORE: "🏪",
}
TAVERN_ICON = "\N{BEER MUG}"


def coin_text(amount: int) -> str:
    """Return an amount of coin, such as ``🪙 1,250``."""
    return f"{COIN} {amount:,}"


def duration_text(span: timedelta) -> str:
    """Return a short duration, such as ``3h 20m`` or ``12m``."""
    minutes = max(int(span.total_seconds() // 60), 0)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def rate_text(state: TaproomState) -> str:
    """Return the takings rate, such as ``2.5 coin an hour``."""
    return f"{state.rate:.3g} coin an hour"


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
