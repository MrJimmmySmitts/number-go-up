"""One plot in the Garden: locked, empty (plant), growing, or ready (harvest)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.garden import Seed
from numbergoup.service.garden import PlotState
from numbergoup.ui_qt.games.garden.look import LOCK, SEED_ICONS, SPROUT
from numbergoup.ui_qt.games.taproom.look import duration_text
from numbergoup.ui_qt.style import set_kind

BAR_STEPS = 1000
CARD_HEIGHT = 190


class PlotCard(QFrame):
    """A plot, with the one thing that can be done with it now."""

    def __init__(
        self,
        state: PlotState,
        seed: Seed,
        *,
        plant: Callable[[int], None],
        harvest: Callable[[int], None],
        parent: QWidget | None = None,
    ) -> None:
        """Show ``state``; ``seed`` is the one an empty plot would get."""
        super().__init__(parent)
        self.state = state
        self.setObjectName("plotCard")
        self.setFixedHeight(CARD_HEIGHT)
        set_kind(self, ready=state.ready, locked=not state.open)
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 12, 12, 12)
        box.setSpacing(6)
        self.icon = QLabel(self._icon())
        self.icon.setObjectName("plotIcon")
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.icon)
        self.text = QLabel(self._text())
        self.text.setObjectName("small")
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text.setWordWrap(True)
        box.addWidget(self.text)
        self.bar: QProgressBar | None = None
        if state.seed is not None and not state.ready:
            self.bar = QProgressBar()
            self.bar.setObjectName("growth")
            self.bar.setRange(0, BAR_STEPS)
            self.bar.setTextVisible(False)
            self.bar.setValue(round(state.progress * BAR_STEPS))
            box.addWidget(self.bar)
        box.addStretch(1)
        self.button: QPushButton | None = None
        if state.open and state.seed is None:
            self.button = QPushButton(f"Plant {seed.label.lower()}")
            set_kind(self.button, kind="secondary", size="small")
            self.button.clicked.connect(lambda _checked=False: plant(state.plot))
        elif state.ready:
            self.button = QPushButton("Harvest")
            set_kind(self.button, kind="primary", size="small")
            self.button.clicked.connect(lambda _checked=False: harvest(state.plot))
        if self.button is not None:
            box.addWidget(self.button)

    def _icon(self) -> str:
        state = self.state
        if not state.open:
            return LOCK
        if state.seed is None:
            return ""
        return SEED_ICONS[state.seed] if state.ready else SPROUT

    def _text(self) -> str:
        state = self.state
        if not state.open:
            return f"Opens at Vigour level {state.opens_at}"
        if state.seed is None:
            return "Empty plot"
        if state.ready:
            return f"{state.seed.label} is ready"
        return f"{state.seed.label} · ready in {duration_text(state.ready_in)}"
