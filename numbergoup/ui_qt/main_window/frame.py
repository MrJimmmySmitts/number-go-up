"""The window's frame: the styled page it's built on, and the day's summary."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QVBoxLayout, QWidget

from numbergoup.design import SPACE_M
from numbergoup.ui_qt.style import stylesheet

if TYPE_CHECKING:
    from sketchkit.palette import Palette

    from numbergoup.service.book import Book


def styled_page(palette: Palette) -> tuple[QWidget, QVBoxLayout]:
    """Return a page in ``palette``'s style, and the column to stack its parts in."""
    page = QWidget()
    page.setObjectName("page")
    page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    page.setStyleSheet(stylesheet(palette))
    column = QVBoxLayout(page)
    column.setContentsMargins(24, 16, 24, 8)
    column.setSpacing(SPACE_M)
    return page, column


def retire(page: QWidget) -> None:
    """Delete a page that's been taken down, stopping its timers first.

    Deleting waits for the event loop, and until then a timer could still fire
    and reach for a closed database or a rebuilt window.
    """
    for timer in page.findChildren(QTimer):
        timer.stop()
    page.deleteLater()


def day_summary(book: Book) -> str:
    """Return today's date and what's been done today, for the title bar."""
    count, xp = book.tasks.today_summary()
    done = f"{count} done today  ·  +{xp:,} XP" if count or xp else "Nothing done yet today"
    day = book.today()
    return f"{day:%A} {day.day} {day:%B}  ·  {done}"
