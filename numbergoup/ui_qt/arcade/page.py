"""A game's page: the way back, the score bar, the game, and how to play.

It takes the place of the Tavern's panels, like the Taproom's page; Back or Esc
goes back to the Taproom. Each finished game is noted
(:meth:`~numbergoup.service.arcade.ArcadeService.finish`), and a new best is
announced.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.palette import skill_colour
from numbergoup.ui_qt.arcade.score_bar import ScoreBar
from numbergoup.ui_qt.arcade.spec import GameSpec
from numbergoup.ui_qt.arcade.view import GameView
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.taproom import GAME_ICONS

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ArcadeHost


class ArcadePage(QWidget):
    """One game, full size."""

    def __init__(self, host: ArcadeHost, parent: QWidget | None = None) -> None:
        """Build the page; :meth:`play` puts a game on it."""
        super().__init__(parent)
        self.host = host
        self._best = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_game())
        top.addWidget(self.back)
        self.title = QLabel("")
        self.title.setObjectName("pageTitle")
        top.addWidget(self.title)
        self.stat = QLabel("")
        top.addWidget(self.stat)
        top.addStretch(1)
        outer.addLayout(top)

        self.bar = ScoreBar()
        outer.addWidget(self.bar)
        self.view = GameView(host)
        outer.addWidget(self.view, 1)
        self.controls = QLabel("")
        self.controls.setObjectName("faint")
        self.controls.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.controls)

        self.bar.pause.clicked.connect(lambda _checked=False: self._toggle_pause())
        self.bar.again.clicked.connect(lambda _checked=False: self.new_game())
        self.view.changed.connect(self.show_play)
        self.view.finished.connect(self._finished)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the Taproom on Esc (the game passes on keys it doesn't use)."""
        if event.key() == Qt.Key.Key_Escape:
            self.host.close_game()
            event.accept()
        else:
            super().keyPressEvent(event)

    def play(self, spec: GameSpec[Any], seed: int | None = None) -> None:
        """Put a new game of ``spec`` on the page (from ``seed``, or a random one)."""
        cabinet = spec.cabinet
        self.title.setText(f"{GAME_ICONS[cabinet]} {cabinet.label}")
        colour = skill_colour(cabinet.stat, self.host.colours)
        self.stat.setText(f"{cabinet.stat.label} game")
        self.stat.setStyleSheet(f"color: {colour}; font-weight: 600;")
        self.controls.setText(f"{spec.controls}  ·  Space pauses  ·  Esc goes back")
        self.view.load(spec, seed)
        self._read_best()

    def new_game(self) -> None:
        """Start again."""
        self.view.again()
        self._read_best()
        self.view.setFocus()

    def opened(self) -> None:
        """Hand the keyboard to the game, now the page is in view."""
        self.view.setFocus()

    def closing(self) -> None:
        """Stop the game's clock: the page is going."""
        self.view.set_paused(True)
        self.view.stop()

    def _toggle_pause(self) -> None:
        self.view.set_paused(not self.view.paused)
        self.view.setFocus()

    def _variant(self) -> str:
        spec, game = self.view.spec, self.view.game
        return spec.variant(game) if spec is not None and game is not None else ""

    def _read_best(self) -> None:
        spec = self.view.spec
        if spec is None:
            return
        best = self.host.call(self.host.book.arcade.best, spec.cabinet, self._variant())
        self._best = best if isinstance(best, int) else 0
        self.show_play()

    def show_play(self) -> None:
        """Show the latest score and time."""
        game = self.view.game
        if game is not None:
            self.bar.show_play(game.score, self._best, game.seconds, paused=self.view.paused)

    def _finished(self) -> None:
        spec, game = self.view.spec, self.view.game
        if spec is None or game is None:
            return
        done = self.host.call(
            self.host.book.arcade.finish, spec.cabinet, game.score, self._variant(), game.seconds
        )
        if done is None:
            return
        if done.new_best:
            self.host.say(f"New best: {done.score:,}!")
        else:
            self.host.say(f"Game over: {done.score:,}. Your best is {done.best_before:,}.")
        self._best = max(self._best, done.score)
        self.show_play()
