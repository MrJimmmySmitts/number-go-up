"""Transitions (Qt): pages, views, windows and panels change smoothly, never jarringly.

Every transition asks the Animations level as it starts:

- :func:`changing` wraps a change to a widget (a page turn, a view switch). It lays a
  picture of how the widget looked over it, makes the change underneath, then lets
  the picture go: sliding away and fading at Full when the change has a direction,
  fading at Full and Reduced otherwise, and not at all with Animations off.
- :class:`WindowFades` fades every dialog and main window in as it opens.
- :func:`stagger_in` fades a row of panels in one after another.

Fading is a change of light, so it runs (short) at Reduced; sliding is movement, so
only at Full. Under Wayland, which can't change a window's opacity
(:mod:`numbergoup.ui_qt.display`), a window's contents fade instead: a :class:`Veil`
in its background colour fades away over them (or in, as it closes).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager

from PySide6.QtCore import (
    Property,
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QObject,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QMainWindow, QWidget

from numbergoup.motion import MEDIUM_MS, SHORT_MS, duration, moves
from numbergoup.ui_qt import motion
from numbergoup.ui_qt.display import windows_can_fade

SLIDE = 0.25
"""How far an old page slides as it goes, as a share of its width."""
STAGGER_MS = 40
"""The pause between one panel starting to fade in and the next."""


@contextmanager
def changing(widget: QWidget, direction: int = 0) -> Iterator[QLabel | None]:
    """Change ``widget`` inside the ``with``; its old look then slides or fades away.

    ``direction`` is ``1`` for forward (the old look slides left), ``-1`` for back, and
    ``0`` for a change with no direction (it fades). Yields the picture laid over the
    widget, or ``None`` when there is nothing to animate.
    """
    ms = duration(MEDIUM_MS if direction else SHORT_MS + 50, motion.level())
    if ms == 0 or not widget.isVisible() or widget.width() <= 0 or widget.height() <= 0:
        yield None
        return
    cover = QLabel(widget)
    cover.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    cover.setPixmap(widget.grab())
    cover.setGeometry(widget.rect())
    try:
        yield cover
    except BaseException:
        cover.deleteLater()
        raise
    cover.show()
    cover.raise_()
    fade = QGraphicsOpacityEffect(cover)
    cover.setGraphicsEffect(fade)
    group = QParallelAnimationGroup(cover)  # owned by the cover: gone with it
    dimming = QPropertyAnimation(fade, b"opacity", group)
    dimming.setStartValue(1.0)
    dimming.setEndValue(0.0)
    dimming.setDuration(ms)
    dimming.setEasingCurve(QEasingCurve.Type.OutCubic)
    group.addAnimation(dimming)
    if direction and moves(motion.level()):
        sliding = QPropertyAnimation(cover, b"pos", group)
        sliding.setStartValue(QPoint(0, 0))
        sliding.setEndValue(QPoint(-direction * round(widget.width() * SLIDE), 0))
        sliding.setDuration(ms)
        sliding.setEasingCurve(QEasingCurve.Type.OutCubic)
        group.addAnimation(sliding)
    group.finished.connect(cover.deleteLater)
    group.start()


WINDOW_TYPES = frozenset({Qt.WindowType.Window, Qt.WindowType.Dialog})
"""The windows that fade in: ordinary windows and dialogs, not menus or tooltips."""


class WindowFades(QObject):
    """Fades each window and dialog in as the app opens it (installed on the application).

    A window coming back from being minimised isn't faded: Windows shows that itself.
    """

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Start a window's fade-in as the app shows it."""
        if (
            event.type() == QEvent.Type.Show
            and not event.spontaneous()
            and isinstance(watched, QWidget)
            and watched.isWindow()
            and watched.windowType() in WINDOW_TYPES
        ):
            fade_in(watched)
        return False


class Veil(QWidget):
    """A cover in a window's background colour, over everything in it (Wayland's fade).

    Its :attr:`opacity` goes from 1 (only the background shows) to 0 (the contents show).
    It lets clicks through, and keeps to the window's size as the window grows.
    """

    def __init__(self, window: QWidget, opacity: float) -> None:
        """Lay a veil over ``window`` at ``opacity``."""
        super().__init__(window)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._colour = background(window)
        self._opacity = opacity
        self._cover()
        self.show()

    def _get_opacity(self) -> float:
        return self._opacity

    def _set_opacity(self, value: float) -> None:
        self._opacity = value
        self._cover()
        self.update()

    opacity = Property(float, _get_opacity, _set_opacity)
    """How much of the background covers the contents, from 0 to 1 (animated)."""

    def _cover(self) -> None:
        parent = self.parentWidget()
        if parent is not None and self.geometry() != parent.rect():
            self.setGeometry(parent.rect())
        self.raise_()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Paint the background colour at the veil's opacity."""
        del event
        colour = QColor(self._colour)
        colour.setAlphaF(max(0.0, min(1.0, self._opacity)))
        QPainter(self).fillRect(self.rect(), colour)


def background(window: QWidget) -> QColor:
    """Return the colour ``window``'s background is painted (its page's, for a main window)."""
    painted = window.centralWidget() if isinstance(window, QMainWindow) else None
    widget = painted or window
    widget.ensurePolished()  # so a stylesheet's background is in its palette
    return widget.palette().color(widget.backgroundRole())


def _veiled(window: QWidget, start: float, end: float, ms: int) -> QPropertyAnimation:
    """Fade a :class:`Veil` over ``window`` from ``start`` to ``end``; it goes when done."""
    veil = Veil(window, start)
    animation = QPropertyAnimation(veil, b"opacity", veil)  # owned by the veil
    animation.setStartValue(start)
    animation.setEndValue(end)
    animation.setDuration(ms)
    animation.setEasingCurve(
        QEasingCurve.Type.OutCubic if end < start else QEasingCurve.Type.InCubic
    )
    animation.finished.connect(veil.deleteLater)
    animation.start()
    return animation


def fade_out(window: QWidget, then: Callable[[], object]) -> bool:
    """Fade ``window`` out, then call ``then``; return ``False`` (nothing done) if Off.

    Under Wayland its contents fade into its background instead (a :class:`Veil`).
    """
    ms = duration(SHORT_MS, motion.level())
    if ms == 0:
        return False
    if not windows_can_fade():
        _veiled(window, 0.0, 1.0, ms).finished.connect(then)
        return True
    going = QPropertyAnimation(window, b"windowOpacity", window)
    going.setStartValue(window.windowOpacity())
    going.setEndValue(0.0)
    going.setDuration(ms)
    going.setEasingCurve(QEasingCurve.Type.InCubic)
    going.finished.connect(then)
    going.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
    return True


def fade_in(window: QWidget) -> QPropertyAnimation | None:
    """Fade ``window`` from clear to solid, or show it at once with Animations off.

    Under Wayland its contents fade in over its background instead (a :class:`Veil`).
    """
    ms = duration(SHORT_MS + 50, motion.level())
    if ms == 0:
        return None
    if not windows_can_fade():
        return _veiled(window, 1.0, 0.0, ms)
    window.setWindowOpacity(0.0)
    rising = QPropertyAnimation(window, b"windowOpacity", window)
    rising.setStartValue(0.0)
    rising.setEndValue(1.0)
    rising.setDuration(ms)
    rising.setEasingCurve(QEasingCurve.Type.OutCubic)
    rising.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
    return rising


def stagger_in(widgets: Sequence[QWidget]) -> None:
    """Fade ``widgets`` in one after another, each a moment after the last.

    The fade is taken off each widget when it's done, so nothing is left slowing its
    drawing. Nothing happens with Animations off.
    """
    ms = duration(MEDIUM_MS, motion.level())
    if ms == 0:
        return
    for order, widget in enumerate(widgets):
        veil = QGraphicsOpacityEffect(widget)
        veil.setOpacity(0.0)
        widget.setGraphicsEffect(veil)
        showing = QPropertyAnimation(veil, b"opacity", widget)
        showing.setStartValue(0.0)
        showing.setEndValue(1.0)
        showing.setDuration(ms)
        showing.setEasingCurve(QEasingCurve.Type.OutCubic)
        showing.finished.connect(
            lambda w=widget: QTimer.singleShot(0, w, lambda: w.setGraphicsEffect(None))  # type: ignore[misc]
        )
        QTimer.singleShot(
            order * STAGGER_MS,
            showing,
            lambda a=showing: a.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped),  # type: ignore[misc]
        )
