"""Amounts of money: read as typed, kept as whole cents, written back with two decimals.

Money is kept in cents (an ``int``), so sums are exact. No currency is named:
the budget is in whatever money you use.
"""

from __future__ import annotations

import re

from numbergoup.domain.errors import UserError

MAX_AMOUNT = 100_000_000_000
"""The most any one amount can be, in cents (a billion)."""
AMOUNT_HINT = "Write an amount such as 12, 12.50 or 1,200."

_TYPED = re.compile(r"[$€£¥]?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?", re.ASCII)


def parse_amount(text: str, *, zero: bool = False) -> int:
    """Return a typed amount (``12``, ``12.5``, ``$1,200.00``) in cents.

    Args:
        text: What was typed.
        zero: Whether nothing (or ``0``) is allowed, as ``0``.

    Raises:
        UserError: If it isn't an amount, is negative, is zero when that's not
            allowed, or is more than :data:`MAX_AMOUNT`.
    """
    typed = text.strip()
    if not typed and zero:
        return 0
    match = _TYPED.fullmatch(typed)
    if match is None:
        raise UserError(AMOUNT_HINT)
    whole = int(match[1].replace(",", ""))
    cents = whole * 100 + int((match[2] or "0").ljust(2, "0"))
    if cents > MAX_AMOUNT:
        raise UserError("That's more than the budget can hold.")
    if cents == 0 and not zero:
        raise UserError("The amount can't be nothing.")
    return cents


def format_amount(cents: int) -> str:
    """Return ``cents`` written as money, such as ``1,234.50``, with a minus sign if negative."""
    sign = "−" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}{whole:,}.{part:02d}"
