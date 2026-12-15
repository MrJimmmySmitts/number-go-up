"""What the display system lets a window do: Wayland can't fade a window or pin it on top.

Under Wayland (most Linux desktops now, Ubuntu's among them), Qt can't change a
window's opacity or keep it above others: it warns "This plugin does not support
setting window opacity", and fading windows that way crashed the app on Linux.
So the window fades (:mod:`numbergoup.ui_qt.transitions`) and the mini window's
"Pin on top" ask here first. There, a window's contents fade instead (drawn by the
app inside its own window, which Wayland allows), and Pin on top is left out.
"""

from __future__ import annotations

from PySide6.QtGui import QGuiApplication


def on_wayland() -> bool:
    """Return whether Qt draws straight to Wayland (not X11 or XWayland, Windows or macOS)."""
    return QGuiApplication.platformName().startswith("wayland")


def windows_can_fade() -> bool:
    """Return whether a whole window can be faded in and out (its opacity changed)."""
    return not on_wayland()


def windows_can_stay_on_top() -> bool:
    """Return whether a window can be pinned above the others."""
    return not on_wayland()
