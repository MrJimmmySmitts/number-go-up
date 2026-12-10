"""How the full version is described to people, the same on the desktop and the phone."""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.licensing import STORE_URL, Feature

if TYPE_CHECKING:
    from sealbox.licence import Licence

TITLE = "Full version"
KEY_HINT = "Paste your licence key here (it starts NGU1-)"
LOCKED_TIP = "Part of the full version: unlock it to add and change things here."


def adds_lines() -> list[str]:
    """Return what the full version adds, a line each, after a line saying what it is."""
    lines = ["The full version adds, on this computer and every linked phone:"]
    lines += [f"•  {feature.label}: {feature.adds}" for feature in Feature]
    lines.append("One key, bought once. No account, and nothing leaves your devices.")
    return lines


def owned_text(licence: Licence) -> str:
    """Return what's said once a key is kept."""
    return (
        f"The full version is unlocked on this profile (key no. {licence.serial},"
        f" {licence.issued:%d %B %Y}), on this computer and every linked phone."
    )


def locked_text(feature: Feature) -> str:
    """Return the line over a locked part: it can be seen, not changed."""
    return f"{feature.label} is part of the full version: you can look, not change."


def store_link() -> str:
    """Return where to buy a key, or ``''`` if there's nowhere yet."""
    return STORE_URL
