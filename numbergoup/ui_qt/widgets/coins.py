"""A burst of coins (Qt): the pixel coin springing out of something done.

The paths are :mod:`numbergoup.coin_burst`'s, shared with the phone. The coin is
drawn without smoothing, so the pixel art stays sharp as it turns. A burst is
movement, so it runs only at Full Animations; at Reduced one coin shows where it
was earned and fades without moving, and at Off there is none (the chips and the
sound still say what was earned).
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QVariantAnimation
from PySide6.QtGui import QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QWidget

from numbergoup.coin_burst import BURST_MS, COIN_SIZE, coin_paths, coin_png, place, reach
from numbergoup.motion import Motion, moves
from numbergoup.ui_qt import motion

_pixmap: list[QPixmap] = []  # loaded once, the first time a burst is drawn


def coin_pixmap() -> QPixmap:
    """Return the coin picture (loaded once)."""
    if not _pixmap:
        picture = QPixmap()
        picture.loadFromData(coin_png(), "PNG")
        _pixmap.append(picture)
    return _pixmap[0]


class CoinBurst(QWidget):
    """One burst of coins over ``parent``, gone once the last has faded."""

    def __init__(
        self, parent: QWidget, origin: QPoint, count: int, *, still: bool = False
    ) -> None:
        """Burst ``count`` coins from ``origin`` (in ``parent``'s coordinates).

        A ``still`` burst is one coin that fades where it is, moving nothing.
        """
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.still = still
        self._paths = coin_paths(1 if still else count)
        self._reach = reach(count)
        span = int(self._reach * 2 + COIN_SIZE)
        rise = int(self._reach * 1.4 + COIN_SIZE)  # the highest a coin climbs, and a coin
        fall = int(self._reach * 0.8 + COIN_SIZE)
        self._origin = QPointF(span / 2, rise)
        self.setGeometry(QRect(origin.x() - span // 2, origin.y() - rise, span, rise + fall))
        self._t = 0.0
        self._animation = QVariantAnimation(self)  # owned by the burst: stops with it
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(BURST_MS)
        self._animation.valueChanged.connect(self._step)
        self._animation.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self._animation.start()

    @property
    def progress(self) -> float:
        """Return how far through the burst it is (0 to 1)."""
        return self._t

    @property
    def count(self) -> int:
        """Return how many coins burst."""
        return len(self._paths)

    def _step(self, value: object) -> None:
        self._t = float(value)  # type: ignore[arg-type]
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw each coin where its path has it, turning and fading."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        picture = coin_pixmap()
        if self.still:
            painter.setOpacity(1 - self._t)
            corner = self._origin - QPointF(COIN_SIZE / 2, COIN_SIZE / 2)
            painter.drawPixmap(round(corner.x()), round(corner.y()), picture)
            return
        for path in self._paths:
            at = place(path, self._t, self._reach)
            painter.setOpacity(at.opacity)
            centre = self._origin + QPointF(at.x, at.y)
            box = QRect(
                round(centre.x() - at.width / 2),
                round(centre.y() - COIN_SIZE / 2),
                max(1, round(at.width)),
                COIN_SIZE,
            )
            painter.drawPixmap(box, picture)


def burst_coins(parent: QWidget, origin: QPoint, count: int) -> CoinBurst | None:
    """Burst ``count`` coins from ``origin`` over ``parent``, as the Animations level allows.

    Full bursts them; Reduced shows one still coin that fades; Off shows none.
    """
    level = motion.level()
    if count <= 0 or level is Motion.OFF:
        return None
    return CoinBurst(parent, origin, count, still=not moves(level))
