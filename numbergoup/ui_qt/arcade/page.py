"""A game's page: the way back, the score bar, the game, and how to play.

It takes the place of the Tavern's panels, like the Taproom's page; Back or Esc
goes back to the Taproom. Each finished game is noted
(:meth:`~numbergoup.service.arcade.ArcadeService.finish`), and a new record (the
best score, or the fastest win against the clock) is announced. The variant
last picked (such as a difficulty) is remembered for each game.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from numbergoup.games.arcade.player import Player
from numbergoup.games.prizes.catalogue import has_prizes
from numbergoup.palette import skill_colour
from numbergoup.service.arcade import variant_setting
from numbergoup.ui_qt.arcade.prizes import PrizesDialog
from numbergoup.ui_qt.arcade.score_bar import ScoreBar
from numbergoup.ui_qt.arcade.spec import GameSpec
from numbergoup.ui_qt.arcade.view import GameView
from numbergoup.ui_qt.style import set_kind
from numbergoup.wording.arcade import clock_text, finished_text
from numbergoup.wording.prizes import box_text, button_text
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
        self._fastest: float | None = None
        self._boxes = 0  # the prize boxes the game on the page has earned and were noted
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
        self.prizes = QPushButton("Prizes")
        set_kind(self.prizes, kind="secondary")
        self.prizes.setToolTip("Open prize boxes, and wear or buy cosmetics")
        self.prizes.clicked.connect(lambda _checked=False: self.show_prizes())
        top.addWidget(self.prizes)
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
        self.view.changed.connect(self._note_boxes)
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
        self.bar.set_captions(spec.counter, timed=cabinet.timed)
        variant = self._remembered(spec)
        self.bar.set_variants(spec.variants, variant, self.pick)
        self.view.load(spec, seed, variant, self._player(spec))
        self._read_best()
        self.prizes.setVisible(has_prizes(cabinet))
        self._show_boxes()

    def pick(self, variant: str) -> None:
        """Start a new game at ``variant``, and remember it."""
        spec = self.view.spec
        if spec is None:
            return
        self.host.call(self.host.book.set_setting, variant_setting(spec.cabinet), variant)
        if variant in self.bar.variant_buttons:
            self.bar.variant_buttons[variant].setChecked(True)
        self.view.load(spec, variant=variant, player=self._player(spec))
        self._read_best()
        self.view.setFocus()

    def _remembered(self, spec: GameSpec[Any]) -> str:
        keys = [key for key, _name in spec.variants]
        if not keys:
            return ""
        stored = self.host.book.setting(variant_setting(spec.cabinet), keys[0])
        return stored if stored in keys else keys[0]

    def new_game(self) -> None:
        """Start again."""
        spec = self.view.spec
        self.view.again(self._player(spec) if spec is not None else None)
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

    def _player(self, spec: GameSpec[Any]) -> Player:
        """Return the game's stat's level and what's worn in it now (plain, if unreadable)."""
        book, cabinet = self.host.book, spec.cabinet
        level = self.host.call(book.arcade.stat_level, cabinet) or 1
        collection = self.host.call(book.prizes.collection)
        return Player(level, collection.worn_in(cabinet) if collection is not None else {})

    def _read_best(self) -> None:
        spec = self.view.spec
        if spec is None:
            return
        scores = self.host.call(self.host.book.arcade.scores)
        if scores is None:
            return
        self._best = scores.best(spec.cabinet, self.view.variant)
        self._fastest = scores.fastest(spec.cabinet, self.view.variant)
        self.show_play()

    def record_text(self) -> str:
        """Return the record to beat: the best score, or the fastest win (a dash before one)."""
        spec, game = self.view.spec, self.view.game
        if spec is not None and spec.cabinet.timed:
            return clock_text(self._fastest) if self._fastest is not None else "–"
        return f"{max(self._best, game.score if game is not None else 0):,}"

    def show_play(self) -> None:
        """Show the latest counter, record and time."""
        spec, game = self.view.spec, self.view.game
        if spec is not None and game is not None:
            self.bar.show_play(
                spec.shown(game), self.record_text(), game.seconds, paused=self.view.paused
            )

    def _note_boxes(self) -> None:
        """Note each prize box the game has earned since the last look (a new game: none)."""
        spec, game = self.view.spec, self.view.game
        if spec is None or game is None:
            return
        earned = spec.prizes(game)
        if earned < self._boxes:  # a new game
            self._boxes = 0
        for _ in range(earned - self._boxes):
            waiting = self.host.call(self.host.book.prizes.earn_box, spec.cabinet)
            if waiting is None:
                return
            self._boxes += 1
            self.host.say(box_text(spec.cabinet, waiting))
            self._show_boxes()

    def show_prizes(self) -> PrizesDialog | None:
        """Open the game's Prizes window, and wait for it to close; return it."""
        spec = self.view.spec
        if spec is None:
            return None
        dialog = PrizesDialog(self.host, spec.cabinet)
        dialog.exec()
        self._show_boxes()
        return dialog

    def _show_boxes(self) -> None:
        """Show how many prize boxes wait, on the Prizes button."""
        spec = self.view.spec
        collection = self.host.call(self.host.book.prizes.collection)
        if spec is not None and collection is not None:
            self.prizes.setText(button_text(collection, spec.cabinet))

    def _finished(self) -> None:
        spec, game = self.view.spec, self.view.game
        if spec is None or game is None:
            return
        arcade, variant = self.host.book.arcade, self.view.variant
        done = self.host.call(
            lambda: arcade.finish(spec.cabinet, game.score, variant, game.seconds, won=game.won)
        )
        if done is None:
            return
        self.host.say(finished_text(done))
        self._best = max(self._best, done.score)
        if done.won and (self._fastest is None or done.seconds < self._fastest):
            self._fastest = done.seconds
        self.show_play()
