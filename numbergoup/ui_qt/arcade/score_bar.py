"""The score bar over a game: its counter, the record, the time, a variant, Pause and New game.

The counter is the score, or what the game says (Minesweeper's mines left).
The record is the best score, or the fastest win for a game against the clock.
A game with variants (such as difficulties) gets a button for each.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.ui_qt.style import set_kind


def clock_text(seconds: float) -> str:
    """Return a time played, such as ``1:05``."""
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"


class ScoreBar(QFrame):
    """Score, best and time on the left; Pause and New game on the right."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the bar; :meth:`show_play` fills it in."""
        super().__init__(parent)
        self.setObjectName("card")
        row = QHBoxLayout(self)
        row.setContentsMargins(20, 10, 20, 10)
        row.setSpacing(28)
        self.score, self.score_caption = self._figure(row, "SCORE")
        self.best, self.best_caption = self._figure(row, "BEST")
        self.time, _ = self._figure(row, "TIME")
        row.addStretch(1)
        self._variants = QHBoxLayout()
        self._variants.setSpacing(6)
        row.addLayout(self._variants)
        self.variant_buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.pause = QPushButton("Pause")
        set_kind(self.pause, kind="secondary", size="small")
        self.pause.setToolTip("Pause or carry on (Space)")
        row.addWidget(self.pause)
        self.again = QPushButton("New game")
        set_kind(self.again, kind="primary", size="small")
        self.again.setToolTip("Start again (Enter, once a game is over)")
        row.addWidget(self.again)

    @staticmethod
    def _figure(row: QHBoxLayout, caption: str) -> tuple[QLabel, QLabel]:
        box = QVBoxLayout()
        box.setSpacing(0)
        name = QLabel(caption)
        name.setObjectName("tiny")
        box.addWidget(name)
        value = QLabel("0")
        value.setObjectName("coinCount")
        box.addWidget(value)
        row.addLayout(box)
        return value, name

    def set_captions(self, counter: str, *, timed: bool) -> None:
        """Name the counter, and the record: the best score, or the best time."""
        self.score_caption.setText(counter)
        self.best_caption.setText("BEST TIME" if timed else "BEST")

    def set_variants(
        self, variants: tuple[tuple[str, str], ...], chosen: str, pick: Callable[[str], None]
    ) -> None:
        """Show a button for each variant (none if there's only one), ``chosen`` pressed."""
        for button in self.variant_buttons.values():
            self._group.removeButton(button)
            button.deleteLater()
        self.variant_buttons = {}
        for key, name in variants if len(variants) > 1 else ():
            button = QPushButton(name)
            set_kind(button, kind="choice")
            button.setCheckable(True)
            button.setChecked(key == chosen)
            button.setToolTip(f"A new game at {name}")
            button.clicked.connect(lambda _checked=False, key=key: pick(key))
            self._group.addButton(button)
            self._variants.addWidget(button)
            self.variant_buttons[key] = button

    def show_play(self, counter: int, record: str, seconds: float, *, paused: bool) -> None:
        """Show the counter, the record to beat, the time, and whether it's paused."""
        self.score.setText(f"{counter:,}")
        self.best.setText(record)
        self.time.setText(clock_text(seconds))
        self.pause.setText("Carry on" if paused else "Pause")
