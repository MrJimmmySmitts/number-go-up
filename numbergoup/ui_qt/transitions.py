"""Transitions (Qt): pages, views, windows and panels change smoothly, never jarringly.

Every transition asks the Animations level as it starts:

- :func:`changing` wraps a change to a widget (a page turn, a view switch). It lays a
  picture of how the widget looked over it, makes the change underneath, then lets
  the picture go: sliding away and fading at Full when the change has a direction,
  fading at Full and Reduced otherwise, and not at all with Animations off.
- :class:`WindowFades` fades every dialog and main window in as it opens.
- :func:`stagger_in` fades a row of panels in one after another.

Fading is a change of light, so it runs (short) at Reduced; sliding is movement, so
only at Full. Under Wayland, whole windows don't fade (it can't change a window's
opacity: :mod:`numbergoup.ui_qt.display`); what's inside them still does.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager

from PySide6.QtCore import (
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
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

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


def fade_out(window: QWidget, then: Callable[[], object]) -> bool:
    """Fade ``window`` out, then call ``then``; return ``False`` (nothing done) if Off.

    Nothing is done under Wayland either (see :mod:`numbergoup.ui_qt.display`).
    """
    ms = duration(SHORT_MS, motion.level())
    if ms == 0 or not windows_can_fade():
        return False
    going = QPropertyAnimation(window, b"windowOpacity", window)
    going.setStartValue(window.windowOpacity())
    going.setEndValue(0.0)
    going.setDuration(ms)
    going.setEasingCurve(QEasingCurve.Type.InCubic)
    going.finished.connect(then)
    going.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
    return True


def fade_in(window: QWidget) -> QPropertyAnimation | None:
    """Fade ``window`` from clear to solid, or show it at once (Animations off, or Wayland)."""
    ms = duration(SHORT_MS + 50, motion.level())
    if ms == 0 or not windows_can_fade():
        return None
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
