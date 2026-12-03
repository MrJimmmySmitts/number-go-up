"""The Garden's page: pick a seed, plant it in empty plots, harvest what's ready.

It's opened from the Taproom (its Garden card, or the Taproom panel) and goes
back there with Back or Esc.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from numbergoup.games.garden import MAX_PLOTS, Seed
from numbergoup.service.garden import GardenState
from numbergoup.ui_qt.games.garden.look import GARDEN_ICON, SEED_ICONS, harvest_text, seed_text
from numbergoup.ui_qt.games.garden.plot_card import PlotCard
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import GardenHost

PLOT_COLUMNS = 6
TICK_MS = 30_000
SEED_SETTING = "garden.seed"


class GardenPage(QWidget):
    """The Garden, full size."""

    def __init__(self, host: GardenHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or the Garden changes."""
        super().__init__(parent)
        self.host = host
        self.cards: list[PlotCard] = []
        self._shown: tuple[object, ...] = ()
        stored = host.book.setting(SEED_SETTING, Seed.MINT.key)
        self.seed = Seed.from_key(stored) or Seed.MINT
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_garden())
        top.addWidget(self.back)
        title = QLabel(f"{GARDEN_ICON} The Garden")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        self.harvest_all = QPushButton("Harvest all")
        set_kind(self.harvest_all, kind="primary")
        self.harvest_all.clicked.connect(lambda _checked=False: self._harvest_all())
        top.addWidget(self.harvest_all)
        outer.addLayout(top)

        summary = QFrame()
        summary.setObjectName("card")
        row = QHBoxLayout(summary)
        row.setContentsMargins(22, 14, 22, 14)
        row.setSpacing(24)
        facts = QVBoxLayout()
        facts.setSpacing(2)
        self.plots_text = QLabel("")
        self.plots_text.setObjectName("strong")
        facts.addWidget(self.plots_text)
        self.kitchen_text = QLabel("")
        self.kitchen_text.setObjectName("small")
        facts.addWidget(self.kitchen_text)
        row.addLayout(facts, 1)
        picker = QHBoxLayout()
        picker.setSpacing(6)
        label = QLabel("Seed to plant:")
        label.setObjectName("small")
        picker.addWidget(label)
        self._seed_group = QButtonGroup(self)
        self.seed_buttons: dict[Seed, QPushButton] = {}
        for seed in Seed:
            button = QPushButton(f"{SEED_ICONS[seed]} {seed.label}")
            button.setCheckable(True)
            set_kind(button, kind="choice")
            button.clicked.connect(lambda _checked=False, seed=seed: self.choose(seed))
            self._seed_group.addButton(button)
            self.seed_buttons[seed] = button
            picker.addWidget(button)
        row.addLayout(picker)
        outer.addWidget(summary)

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("galleryInner")
        self._grid = QGridLayout(inner)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(12)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        for column in range(PLOT_COLUMNS):
            self._grid.setColumnStretch(column, 1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_garden)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(TICK_MS)

    def choose(self, seed: Seed) -> None:
        """Make ``seed`` the one empty plots get (remembered on this device)."""
        self.seed = seed
        self.host.call(self.host.book.set_setting, SEED_SETTING, seed.key)
        self.refresh(force=True)

    def opened(self) -> None:
        """Show the latest (plots rebuilt), now the page is in view."""
        self.refresh(force=True)
        self.back.setFocus()

    def refresh(self, *, force: bool = False) -> None:
        """Show the latest plots, seeds and kitchen."""
        state = self.host.call(self.host.book.garden.state)
        if state is None:
            return
        unlocked = {s.seed for s in state.seeds if s.reason is None}
        if self.seed not in unlocked:
            self.seed = Seed.MINT
        for seed_state in state.seeds:
            button = self.seed_buttons[seed_state.seed]
            button.setEnabled(seed_state.reason is None)
            button.setChecked(seed_state.seed is self.seed)
            tip = seed_text(seed_state.seed, seed_state.grow_time)
            button.setToolTip(f"{tip} {seed_state.reason}" if seed_state.reason else tip)
        self.plots_text.setText(self._plots_text(state))
        self.kitchen_text.setText(
            f"Kitchen: takings +{state.kitchen_bonus:.0%} from fresh harvests."
            if state.kitchen_bonus
            else "Kitchen: empty. Harvests raise the Taproom's takings for a while."
        )
        self.harvest_all.setEnabled(state.ready > 0)
        self.harvest_all.setText(f"Harvest all ({state.ready})" if state.ready else "Harvest all")
        self._show_plots(state, force=force)

    @staticmethod
    def _plots_text(state: GardenState) -> str:
        text = f"Vigour level {state.vigour_level}  ·  {state.open_plots} of {MAX_PLOTS} plots"
        locked = [plot for plot in state.plots if not plot.open]
        if locked:
            text += f"  ·  next plot at Vigour level {locked[0].opens_at}"
        return text

    def _show_plots(self, state: GardenState, *, force: bool) -> None:
        shown = (state.plots, self.seed)
        if shown == self._shown and not force:
            return
        self._shown = shown
        for card in self.cards:
            card.deleteLater()
        self.cards = [
            PlotCard(plot, self.seed, plant=self._plant, harvest=self._harvest)
            for plot in state.plots
        ]
        for index, card in enumerate(self.cards):
            self._grid.addWidget(card, index // PLOT_COLUMNS, index % PLOT_COLUMNS)

    def _plant(self, plot: int) -> None:
        if self.host.call(self._do_plant, plot):
            self.host.say(f"Planted {self.seed.label.lower()}.")

    def _do_plant(self, plot: int) -> bool:
        self.host.book.garden.plant(plot, self.seed)
        return True

    def _harvest(self, plot: int) -> None:
        seed = self.host.call(self.host.book.garden.harvest, plot)
        if seed is not None:
            self.host.say(harvest_text([seed]))

    def _harvest_all(self) -> None:
        seeds = self.host.call(self.host.book.garden.harvest_all)
        if seeds:
            self.host.say(harvest_text(seeds))
