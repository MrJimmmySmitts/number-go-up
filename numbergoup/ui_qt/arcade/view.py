"""The game view: runs a game in real time, draws it, and passes it the player's input.

A timer wakes about 60 times a second; a
:class:`~arcadekit.core.Stepper` turns the real time since the
last frame into the game's fixed steps. Keys map onto the game's controls
(the spec's ``keys``); clicks go to the game in its own units. Space pauses and
carries on, and so does losing focus (switching windows) or the view being
hidden, so a game never runs on unseen. Enter starts a new game once one is over.
"""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING, Any

from arcadekit.core import ArcadeGame, Phase, Stepper
from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFocusEvent,
    QFont,
    QHideEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget
from sketchkit.fit import Fit
from sketchkit.qt.sketch import MARGIN, QtSketch

from numbergoup.games.arcade.player import Player
from numbergoup.ui_qt.arcade.spec import AGAIN_KEYS, PAUSE_KEY, GameSpec

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import Coloured

FRAME_MS = 16
PAUSED = "Paused · press Space or click to carry on"
OVER = "Game over · Enter for a new game"
BANNER_ALPHA = 0.94
BANNER_DROP = 16  # pixels below the top of the play area


class GameView(QWidget):
    """One game being played."""

    changed = Signal()
    """Emitted after a frame that moved the game on, or a pause or a new game."""
    finished = Signal()
    """Emitted once when the game ends."""

    def __init__(self, host: Coloured, parent: QWidget | None = None) -> None:
        """Make an empty view; :meth:`load` puts a game in it."""
        super().__init__(parent)
        self.host = host
        self.spec: GameSpec[Any] | None = None
        self.game: ArcadeGame | None = None
        self.variant = ""
        self.player = Player()  # the stat's level and what's worn
        self._paused = False
        self._reported = False
        self._clock = QElapsedTimer()
        self._stepper = Stepper()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.tick)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(240, 180)

    # ----- the game -----

    def load(
        self,
        spec: GameSpec[Any],
        seed: int | None = None,
        variant: str = "",
        player: Player | None = None,
    ) -> None:
        """Start a new game of ``spec`` at ``variant``, for ``player``.

        It's played from ``seed``, or a random one.
        """
        self.spec = spec
        self.variant = variant
        self.player = player or Player()
        self.setMouseTracking(spec.follows_mouse)
        seed = secrets.randbelow(2**31) if seed is None else seed
        self.game = spec.make(seed, variant, self.player)
        self._paused = False
        self._reported = False
        self._stepper.reset()
        self._clock.restart()
        self._timer.start(FRAME_MS)
        self.update()
        self.changed.emit()

    def again(self, player: Player | None = None) -> None:
        """Start a new game of the same spec and variant (for ``player``, if given)."""
        if self.spec is not None:
            self.load(self.spec, variant=self.variant, player=player or self.player)

    def stop(self) -> None:
        """Stop the clock (the page is leaving)."""
        self._timer.stop()
        if self.game is not None:
            self.game.let_go()

    @property
    def paused(self) -> bool:
        """Return whether play is paused."""
        return self._paused

    def set_paused(self, on: bool) -> None:
        """Pause play (letting every key go), or carry on."""
        if self.game is None or on == self._paused:
            return
        if on and self.game.phase is not Phase.PLAYING:
            return  # nothing to pause
        self._paused = on
        if on:
            self.game.let_go()
        self._stepper.reset()
        self._clock.restart()
        self.update()
        self.changed.emit()

    def tick(self, seconds: float | None = None) -> None:
        """Move the game on by the time since the last frame (or ``seconds``, in tests)."""
        elapsed = self._clock.restart() / 1000 if seconds is None else seconds
        if self.game is None or self._paused:
            return
        steps = self._stepper.advance(elapsed)
        for _ in range(steps):
            self.game.step()
        if steps:
            self.update()
            self.changed.emit()
        if self.game.over and not self._reported:
            self._reported = True
            self.update()
            self.finished.emit()

    # ----- input -----

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Pass a mapped key to the game; Space pauses; Enter plays again once it's over."""
        if self.game is None or self.spec is None or event.isAutoRepeat():
            super().keyPressEvent(event)
            return
        key = Qt.Key(event.key())
        if key == PAUSE_KEY:
            self.set_paused(not self._paused)
        elif key in AGAIN_KEYS and self.game.over:
            self.again()
        elif key in self.spec.keys:
            self.set_paused(False)
            self.game.press(self.spec.keys[key])
            self.update()
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Let a mapped key go."""
        if self.game is None or self.spec is None or event.isAutoRepeat():
            return
        key = Qt.Key(event.key())
        if key in self.spec.keys:
            self.game.release(self.spec.keys[key])

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Carry on if paused; otherwise pass the click to the game, in its units."""
        self.setFocus()
        if self.game is None:
            return
        if self._paused:
            self.set_paused(False)
            return
        at = self.fit().to_game(event.position().x(), event.position().y())
        if 0 <= at.x <= self.game.width and 0 <= at.y <= self.game.height:
            alt = event.button() == Qt.MouseButton.RightButton
            self.game.point(at.x, at.y, alt=alt)
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Pass the mouse's moves to a game steered by it (not while paused)."""
        if self.game is None or self.spec is None or not self.spec.follows_mouse:
            return
        if self._paused:
            return
        at = self.fit().to_game(event.position().x(), event.position().y())
        self.game.aim(at.x, at.y)

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802 - Qt's name
        """Pause when the player looks away."""
        self.set_paused(True)
        super().focusOutEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt's name
        """Pause when the view is hidden."""
        self.set_paused(True)
        super().hideEvent(event)

    # ----- drawing -----

    def fit(self) -> Fit:
        """Return how the game's units sit on the view."""
        game = self.game
        width, height = (game.width, game.height) if game is not None else (1.0, 1.0)
        return Fit.of(width, height, self.width(), self.height(), MARGIN)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the game, and a note over it when it's waiting, paused or over."""
        del event
        if self.game is None or self.spec is None:
            return
        painter = QPainter(self)
        try:
            sketch = QtSketch(painter, self.fit(), self.host.colours)
            if self._paused and self.spec.cabinet.timed:
                # Against the clock, a pause hides the play: no thinking time off the clock.
                sketch.frame(0, 0, self.game.width, self.game.height)
            else:
                self.spec.draw(sketch, self.game)
            note = self.note()
            if note:
                self._banner(painter, note)
        finally:
            painter.end()

    def note(self) -> str:
        """Return what's written over the game: how to start, paused, or over."""
        if self.game is None or self.spec is None:
            return ""
        if self.game.over:
            return OVER if self.spec.over_banner else ""
        if self._paused:
            return PAUSED
        if self.spec.waiting(self.game):
            return self.spec.ready
        return ""

    def _banner(self, painter: QPainter, words: str) -> None:
        colours = self.host.colours
        font = QFont(painter.font())
        font.setPointSizeF(12)
        font.setBold(True)
        painter.setFont(font)
        width = painter.fontMetrics().horizontalAdvance(words) + 48
        height = painter.fontMetrics().height() + 28
        fit = self.fit()
        if self.spec is not None and self.spec.banner_at is not None:
            top = fit.to_screen(0, self.spec.banner_at)[1] - height / 2
        else:
            top = fit.top + BANNER_DROP  # near the top, leaving the play in sight
        area = QRectF((self.width() - width) / 2, top, width, height)
        backing = QColor(colours.raised)
        backing.setAlphaF(BANNER_ALPHA)
        painter.setBrush(backing)
        painter.setPen(QColor(colours.border))
        painter.drawRoundedRect(area, 12, 12)
        painter.setPen(QColor(colours.text))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, words)
