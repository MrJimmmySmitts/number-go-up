"""The score bar over a game: its score, the best, the time played, Pause and New game."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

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
        self.score = self._figure(row, "SCORE")
        self.best = self._figure(row, "BEST")
        self.time = self._figure(row, "TIME")
        row.addStretch(1)
        self.pause = QPushButton("Pause")
        set_kind(self.pause, kind="secondary", size="small")
        self.pause.setToolTip("Pause or carry on (Space)")
        row.addWidget(self.pause)
        self.again = QPushButton("New game")
        set_kind(self.again, kind="primary", size="small")
        self.again.setToolTip("Start again (Enter, once a game is over)")
        row.addWidget(self.again)

    @staticmethod
    def _figure(row: QHBoxLayout, caption: str) -> QLabel:
        box = QVBoxLayout()
        box.setSpacing(0)
        name = QLabel(caption)
        name.setObjectName("tiny")
        box.addWidget(name)
        value = QLabel("0")
        value.setObjectName("coinCount")
        box.addWidget(value)
        row.addLayout(box)
        return value

    def show_play(self, score: int, best: int, seconds: float, *, paused: bool) -> None:
        """Show the game's score and time, the best to beat, and whether it's paused."""
        self.score.setText(f"{score:,}")
        self.best.setText(f"{max(best, score):,}")
        self.time.setText(clock_text(seconds))
        self.pause.setText("Carry on" if paused else "Pause")
