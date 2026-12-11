"""Tooltips (Qt): a heading in the theme's highlight over plain lines, shown in the theme.

The tooltip's look (its background and the border in the highlight) is in
:func:`numbergoup.ui_qt.style.tooltip_stylesheet`. :func:`tip` gives the text a heading,
so a tooltip reads at a glance: what the thing is, then what it means.

Qt shows a widget's tooltip with that widget's own stylesheet, so a pill's colours (or
a label's) would colour its tooltip too. :class:`ThemedTips` shows every tooltip for the
nearest page or window with the app's stylesheet instead (which has the themed tooltip),
while still hiding it when the pointer leaves the widget.
"""

from __future__ import annotations

from html import escape

from PySide6.QtCore import QEvent, QObject, QPoint, QRect
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QToolTip, QWidget
from sketchkit.palette import Palette

from numbergoup.design import roles


def tip(palette: Palette, heading: str, *lines: str) -> str:
    """Return a tooltip: ``heading`` in the highlight, bold, then each of ``lines``."""
    top = f'<b style="color: {roles(palette).accent_text};">{escape(heading)}</b>'
    rest = "".join(f"<br>{escape(line)}" for line in lines)
    return f"<p style='white-space: pre;'>{top}{rest}</p>"


class ThemedTips(QObject):
    """An application event filter that shows each tooltip in its window's theme."""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Show ``watched``'s tooltip for its themed page, over the widget's own rectangle."""
        if (
            event.type() != QEvent.Type.ToolTip
            or not isinstance(event, QHelpEvent)
            or not isinstance(watched, QWidget)
            or not watched.toolTip()
        ):
            return False
        host = themed(watched)
        area = QRect(watched.mapTo(host, QPoint(0, 0)), watched.size())
        if QToolTip.isVisible() and QToolTip.text() != watched.toolTip():
            # Qt reuses a showing tooltip for the next and loses its padding then. Its own
            # hiding waits, so hide it now: Qt then makes the next one afresh, in the theme.
            for label in QApplication.topLevelWidgets():
                if label.objectName() == "qtooltip_label" and label.isVisible():
                    label.hide()
        QToolTip.showText(event.globalPos(), watched.toolTip(), host, area)
        return True


def themed(widget: QWidget) -> QWidget:
    """Return the nearest page or window above ``widget`` styled with the app's stylesheet.

    That is the first ancestor whose stylesheet has the themed tooltip (a page, a dialog),
    or the window itself if none has.
    """
    current: QWidget | None = widget.parentWidget()
    while current is not None:
        if "QToolTip" in current.styleSheet():
            return current
        current = current.parentWidget()
    return widget.window()
