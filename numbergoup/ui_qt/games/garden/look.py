"""How the Garden looks and reads: seed icons and the words for growing and harvests."""

from __future__ import annotations

from datetime import timedelta

from numbergoup.games.garden import Seed
from numbergoup.ui_qt.games.taproom.look import duration_text

GARDEN_ICON = "\N{HERB}"
SPROUT = "\N{SEEDLING}"
LOCK = "\N{LOCK}"
SEED_ICONS = {
    Seed.MINT: "\N{HERB}",
    Seed.LAVENDER: "\N{BLOSSOM}",
    Seed.MOONPETAL: "\N{CRESCENT MOON}",
}


def hours_text(hours: float) -> str:
    """Return a whole number of hours, such as ``12h``."""
    return duration_text(timedelta(hours=hours))


def seed_text(seed: Seed, grow_time: timedelta) -> str:
    """Return what a seed does, such as its grow time and kitchen boost."""
    return (
        f"{seed.label}: grows in {duration_text(grow_time)}; its harvest raises the"
        f" Taproom's takings by {seed.boost:.0%} for {hours_text(seed.boost_hours)}."
    )


def harvest_text(seeds: list[Seed]) -> str:
    """Return what a harvest brought in, such as ``Harvested 2 mint and 1 lavender``."""
    counts = {seed: seeds.count(seed) for seed in Seed if seed in seeds}
    parts = [f"{count} {seed.label.lower()}" for seed, count in counts.items()]
    listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return f"Harvested {listed}: the kitchen is stocked."
