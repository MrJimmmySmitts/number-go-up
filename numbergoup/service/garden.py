"""The Garden: what its page shows, and planting and harvesting.

The Garden opens once its room is built in the Taproom. Harvests stock the
Taproom's kitchen (see :mod:`numbergoup.games.garden`), which
:class:`~numbergoup.service.taproom.TaproomService` counts in the takings.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import garden as rules
from numbergoup.games import taproom
from numbergoup.games.garden import Garden, Seed
from numbergoup.games.ledger import utc_now
from numbergoup.service.hub import TOPIC_TAPROOM, Hub
from numbergoup.service.progress import ProgressService
from numbergoup.storage.ledger import LedgerStore

NOT_BUILT = "Build the Garden in the Taproom first."


@dataclass(frozen=True)
class PlotState:
    """One plot as the Garden page shows it."""

    plot: int
    open: bool
    seed: Seed | None  # what's growing, if anything
    progress: float  # 0 to 1
    ready_in: timedelta  # zero when ready (or empty)
    opens_at: int  # the Vigour level that opens it

    @property
    def ready(self) -> bool:
        """Return whether something here is ready to harvest."""
        return self.seed is not None and self.ready_in <= timedelta(0)


@dataclass(frozen=True)
class SeedState:
    """A seed, and why it can't be planted yet (``None`` if it can)."""

    seed: Seed
    grow_time: timedelta
    reason: str | None


@dataclass(frozen=True)
class GardenState:
    """Everything the Garden shows at one moment."""

    built: bool
    vigour_level: int
    plots: tuple[PlotState, ...]  # every plot, open or not
    seeds: tuple[SeedState, ...]
    kitchen_bonus: float  # 0.25 is takings a quarter higher

    @property
    def open_plots(self) -> int:
        """Return how many plots are open."""
        return sum(1 for plot in self.plots if plot.open)

    @property
    def ready(self) -> int:
        """Return how many plots are ready to harvest."""
        return sum(1 for plot in self.plots if plot.ready)

    @property
    def growing(self) -> int:
        """Return how many plots are still growing."""
        return sum(1 for plot in self.plots if plot.seed is not None and not plot.ready)


class GardenService:
    """Planting, growing and harvesting."""

    def __init__(
        self, hub: Hub, progress: ProgressService, now: Callable[[], datetime] = utc_now
    ) -> None:
        """Work with ``hub``'s database; ``now`` supplies the time (UTC)."""
        self._hub = hub
        self._progress = progress
        self._now = now
        self._store = LedgerStore(hub.database)

    def garden(self) -> Garden:
        """Return the Garden as its ledger makes it."""
        return rules.build(self._store.entries(rules.GAME))

    def built(self) -> bool:
        """Return whether the Garden's room has been built."""
        return taproom.Room.GARDEN in taproom.build(self._store.entries(taproom.GAME)).rooms

    def _vigour(self) -> int:
        return self._progress.skills()[Skill.VIGOUR].level

    def state(self) -> GardenState:
        """Return everything the Garden shows now."""
        garden = self.garden()
        now = self._now()
        vigour = self._vigour()
        open_plots = rules.plot_count(vigour)
        plots = []
        for plot in range(rules.MAX_PLOTS):
            planting = garden.growing.get(plot)
            ready_in = (
                max(planting.ready_at(vigour) - now, timedelta(0)) if planting else timedelta(0)
            )
            plots.append(
                PlotState(
                    plot=plot,
                    open=plot < open_plots,
                    seed=planting.seed if planting else None,
                    progress=planting.progress(now, vigour) if planting else 0.0,
                    ready_in=ready_in,
                    opens_at=rules.vigour_level_for_plot(plot),
                )
            )
        seeds = tuple(
            SeedState(
                seed,
                rules.grow_time(seed, vigour),
                None if vigour >= seed.vigour else f"Needs Vigour level {seed.vigour}.",
            )
            for seed in Seed
        )
        return GardenState(
            built=self.built(),
            vigour_level=vigour,
            plots=tuple(plots),
            seeds=seeds,
            kitchen_bonus=garden.kitchen_bonus(now),
        )

    def plant(self, plot: int, seed: Seed) -> None:
        """Plant ``seed`` in ``plot`` (``UserError`` if it can't be planted there now)."""
        if not self.built():
            raise UserError(NOT_BUILT)
        reason = rules.why_not_plant(self.garden(), plot, seed, self._vigour())
        if reason is not None:
            raise UserError(reason)
        self._store.add(rules.GAME, rules.PLANT, self._now(), {"plot": plot, "seed": seed.key})
        self._hub.notify(TOPIC_TAPROOM)

    def harvest(self, plot: int) -> Seed:
        """Harvest ``plot``; return what it grew (``UserError`` if it isn't ready)."""
        garden = self.garden()
        reason = rules.why_not_harvest(garden, plot, self._now(), self._vigour())
        if reason is not None:
            raise UserError(reason)
        self._store.add(rules.GAME, rules.HARVEST, self._now(), {"plot": plot})
        self._hub.notify(TOPIC_TAPROOM)
        return garden.growing[plot].seed

    def harvest_all(self) -> list[Seed]:
        """Harvest every plot that's ready; return what they grew."""
        garden = self.garden()
        now, vigour = self._now(), self._vigour()
        ready = [
            plot
            for plot in sorted(garden.growing)
            if rules.why_not_harvest(garden, plot, now, vigour) is None
        ]
        for plot in ready:
            self._store.add(rules.GAME, rules.HARVEST, now, {"plot": plot})
        if ready:
            self._hub.notify(TOPIC_TAPROOM)
        return [garden.growing[plot].seed for plot in ready]
