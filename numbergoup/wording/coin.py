"""How coin reads: the coin sign and amounts, shown wherever coin is."""

from __future__ import annotations

COIN = "\N{COIN}"


def coin_text(amount: int) -> str:
    """Return an amount of coin, such as ``🪙 1,250``."""
    return f"{COIN} {amount:,}"
