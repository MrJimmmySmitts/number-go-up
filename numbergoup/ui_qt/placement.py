"""Reading and restoring where a window sits, on the monitor it should be on (Qt).

The rules are :mod:`numbergoup.domain.window_place`'s; this module measures Qt's
windows and monitors for them. A place keeps the frame's top-left (where Qt moves a
window to) and the size inside the frame (what Qt resizes), relative to the
monitor's work area.

On Windows and X11 the app places its windows itself. Wayland doesn't let an app
know or choose where its windows are: there a window just opens (maximised, if it
was), and the desktop places it.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from numbergoup.domain.window_place import Place, Rect, fit, relative
from numbergoup.ui_qt.display import on_wayland


def rect_of(rect: QRect) -> Rect:
    """Return a Qt rectangle as left, top, width and height."""
    return rect.x(), rect.y(), rect.width(), rect.height()


def area_of(screen: QScreen) -> Rect:
    """Return a monitor's work area: the screen less the taskbar and docks."""
    return rect_of(screen.availableGeometry())


def screen_named(name: str) -> QScreen | None:
    """Return the monitor called ``name``, if it's still connected."""
    return next((s for s in QGuiApplication.screens() if s.name() == name), None)


def screen_of(window: QWidget) -> QScreen:
    """Return the monitor ``window`` is on (the primary one if Qt can't say).

    PySide can hand back a monitor whose wrapper it has already let go of (it happened
    after several windows had come and gone), so one it says is gone counts as none.
    """
    screen = window.screen()
    return screen if screen is not None and isValid(screen) else QGuiApplication.primaryScreen()


def place_of(window: QWidget) -> Place:
    """Return where ``window`` sits now, relative to its monitor.

    A maximised window keeps the place it goes back to when it's restored. A snapped
    window (Windows' Snap, a Linux desktop's tiling) is kept where it's snapped to.
    """
    screen = screen_of(window)
    maximised = window.isMaximized()
    if maximised:
        normal = window.normalGeometry()
        corner, size = normal.topLeft(), normal.size()
    else:
        corner, size = window.frameGeometry().topLeft(), window.size()
    frame = (corner.x(), corner.y(), size.width(), size.height())
    x, y, width, height = relative(frame, area_of(screen))
    return Place(screen.name(), x, y, width, height, maximised)


def target_screen(place: Place | None, prefer: QScreen | None = None) -> QScreen:
    """Return the monitor a window opens on: ``prefer``'s, its own, or the primary one."""
    if prefer is not None:
        return prefer
    found = screen_named(place.screen) if place is not None else None
    return found or QGuiApplication.primaryScreen()


def put(window: QWidget, place: Place, screen: QScreen) -> Rect:
    """Move and size ``window`` (shown or not) to ``place`` on ``screen``; return where.

    It's kept inside the monitor's work area, and never smaller than its minimum size.
    """
    least = (window.minimumWidth(), window.minimumHeight())
    x, y, width, height = fit(place.rect, area_of(screen), least)
    if not on_wayland():
        window.move(QPoint(x, y))
    window.resize(QSize(width, height))
    return x, y, width, height


def show_placed(window: QWidget, place: Place | None, screen: QScreen) -> None:
    """Show ``window`` at ``place`` on ``screen``: maximised there with none, or if it was.

    A window hidden while maximised (as Mini view hides the full window) and going back
    maximised on the same monitor is just shown: taking a hidden window out of maximised
    and back leaves it maximised but laid out at its normal size, the rest unpainted.
    """
    maximise = place is None or place.maximised
    if maximise and window.isMaximized() and screen_of(window) == screen:
        window.showMaximized()
        return
    if window.isMaximized():
        window.setWindowState(Qt.WindowState.WindowNoState)
    if place is not None:
        put(window, place, screen)
    elif not on_wayland():
        window.move(screen.availableGeometry().topLeft())
    if place is None or place.maximised:
        window.showMaximized()
    else:
        window.show()
