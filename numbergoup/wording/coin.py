"""How coin reads: the coin sign and amounts, shown wherever coin is.

The sign is a character in the words, so they stay plain text wherever they go; each
UI draws the coin's picture in its place (:func:`coin_pieces`).
"""

from __future__ import annotations

COIN = "\N{COIN}"


def coin_text(amount: int) -> str:
    """Return an amount of coin, such as ``🪙 1,250``."""
    return f"{COIN} {amount:,}"


def coin_pieces(text: str) -> list[str | None]:
    """Split ``text`` at its coin signs: the words between them, and ``None`` for each coin.

    Empty pieces are left out, so ``"+🪙 4"`` gives ``["+", None, " 4"]``.
    """
    pieces: list[str | None] = []
    for i, words in enumerate(text.split(COIN)):
        if i:
            pieces.append(None)
        if words:
            pieces.append(words)
    return pieces
