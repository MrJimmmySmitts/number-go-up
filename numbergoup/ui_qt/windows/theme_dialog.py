"""The Theme window (Qt): a background, and the highlight it glows in.

A choice takes effect at once, so the window behind shows what it looks like; the
window then restyles itself in the new colours.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QEnterEvent, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import (
    CORNER_M,
    CORNER_S,
    LABEL_LARGE,
    SPACE_M,
    SPACE_S,
    SPACE_XL,
    SPACE_XS,
    roles,
)
from numbergoup.palette import Background, Highlight, choices_of, theme
from numbergoup.ui_qt.style import set_kind, stylesheet

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ThemeHost

TITLE = "Theme"
INTRO = "Pick a background, and the highlight its banners and buttons glow in."
SWATCH = QSize(128, 104)
PREVIEW_HEIGHT = 64


def _draw_preview(painter: QPainter, area: QRectF, shown: Palette) -> None:
    """Draw a tiny window in ``shown``: a panel with its banner, a line of text and a bar."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(shown.bg))
    painter.drawRoundedRect(area, CORNER_S, CORNER_S)
    panel = area.adjusted(SPACE_S, SPACE_S, -SPACE_S, -SPACE_S)
    painter.setBrush(QColor(shown.surface))
    painter.setPen(QPen(QColor(shown.border), 1))
    painter.drawRoundedRect(panel, CORNER_S, CORNER_S)
    painter.setPen(Qt.PenStyle.NoPen)
    banner = QRectF(panel.left() + 1, panel.top() + 1, panel.width() - 2, SPACE_M)
    painter.setBrush(QColor(roles(shown).banner))
    painter.drawRect(banner)
    painter.setBrush(QColor(shown.primary))
    painter.drawRect(QRectF(banner.left(), banner.bottom(), banner.width(), 1))
    left, width = panel.left() + SPACE_S, panel.width() - 2 * SPACE_S
    painter.drawRoundedRect(QRectF(left, banner.top() + SPACE_XS, width * 0.45, SPACE_XS), 2, 2)
    painter.setBrush(QColor(shown.muted))
    painter.drawRoundedRect(QRectF(left, banner.bottom() + 6, width * 0.6, SPACE_XS), 2, 2)
    bar = QRectF(left, panel.bottom() - SPACE_S - 2, width, SPACE_XS)
    painter.setBrush(QColor(shown.track))
    painter.drawRoundedRect(bar, 2, 2)
    painter.setBrush(QColor(shown.primary))
    painter.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * 0.62, bar.height()), 2, 2)


class ThemeSwatch(QAbstractButton):
    """One choice to pick: a small picture of the theme it gives, with its name."""

    def __init__(self, name: str, shows: Palette, *, chrome: Palette) -> None:
        """Show ``shows`` labelled ``name``, framed in ``chrome``'s colours."""
        super().__init__()
        self.name = name
        self.shows = shows
        self.chrome = chrome
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(SWATCH)
        self.setAccessibleName(name)

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the theme's little window, then the name."""
        chrome = roles(self.chrome)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        whole = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        edge = QColor(chrome.accent if self.isChecked() else chrome.border)
        if self.underMouse() and not self.isChecked():
            edge = QColor(chrome.muted)
        painter.setPen(QPen(edge, 2 if self.isChecked() else 1))
        painter.setBrush(QColor(chrome.surface))
        painter.drawRoundedRect(whole, CORNER_M, CORNER_M)

        inner = whole.width() - 2 * SPACE_S
        preview = QRectF(whole.left() + SPACE_S, whole.top() + SPACE_S, inner, PREVIEW_HEIGHT)
        _draw_preview(painter, preview, self.shows)

        font = QFont(self.font())
        font.setPixelSize(LABEL_LARGE.size)
        font.setWeight(QFont.Weight(LABEL_LARGE.weight))
        painter.setFont(font)
        painter.setPen(QColor(chrome.accent_text if self.isChecked() else chrome.text))
        name_area = QRectF(
            whole.left(), preview.bottom(), whole.width(), whole.bottom() - preview.bottom()
        )
        painter.drawText(name_area, Qt.AlignmentFlag.AlignCenter, self.name)
        painter.end()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802 - Qt's name
        """Redraw with the hover outline."""
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt's name
        """Redraw without the hover outline."""
        self.update()
        super().leaveEvent(event)


class ThemeDialog(QDialog):
    """Choose a background and a highlight; each choice shows at once."""

    def __init__(self, host: ThemeHost) -> None:
        """Build the window for ``host``, showing its current theme."""
        super().__init__(host.dialog_parent())
        self.host = host
        self.setWindowTitle(TITLE)
        self.setObjectName("page")
        self._box = QVBoxLayout(self)
        self._box.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        self._box.setSpacing(SPACE_M)
        self._content: QWidget | None = None
        self.backgrounds: dict[Background, ThemeSwatch] = {}
        self.highlights: dict[Highlight, ThemeSwatch] = {}
        self._fill()

    def choose(
        self, background: Background | None = None, highlight: Highlight | None = None
    ) -> None:
        """Switch to ``background`` and/or ``highlight``, keeping whatever isn't given."""
        current = choices_of(self.host.colours)
        wanted = (background or current[0], highlight or current[1])
        if wanted == current:
            return
        self.host.set_theme(*wanted)
        self._fill()

    def _fill(self) -> None:
        palette = self.host.colours
        background, highlight = choices_of(palette)
        self.setStyleSheet(
            stylesheet(palette) + f" QDialog#page {{ background: {palette.surface}; }}"
        )
        if self._content is not None:
            self._box.removeWidget(self._content)
            self._content.deleteLater()
        self._content = content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE_M)
        self._box.insertWidget(0, content)

        heading = QLabel(TITLE.upper())
        heading.setObjectName("tiny")
        column.addWidget(heading)
        intro = QLabel(INTRO)
        intro.setObjectName("small")
        intro.setWordWrap(True)
        column.addWidget(intro)

        self.backgrounds = {}
        row = self._row(column, "Background")
        for option in Background:
            swatch = ThemeSwatch(option.label, theme(option, highlight), chrome=palette)
            swatch.setToolTip(f"{option.label}: click to try it")
            swatch.setChecked(option is background)
            swatch.clicked.connect(lambda _checked=False, o=option: self.choose(background=o))
            self.backgrounds[option] = swatch
            row.addWidget(swatch)
        row.addStretch(1)

        self.highlights = {}
        row = self._row(column, "Highlight")
        for shade in Highlight:
            swatch = ThemeSwatch(shade.label, theme(background, shade), chrome=palette)
            swatch.setToolTip(f"{shade.label}: click to try it")
            swatch.setChecked(shade is highlight)
            swatch.clicked.connect(lambda _checked=False, s=shade: self.choose(highlight=s))
            self.highlights[shade] = swatch
            row.addWidget(swatch)
        row.addStretch(1)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close = QPushButton("Done")
        close.setToolTip("Keep this theme")
        set_kind(close, kind="primary")
        close.setDefault(True)
        close.clicked.connect(lambda _checked=False: self.accept())
        close_row.addWidget(close)
        column.addLayout(close_row)

    @staticmethod
    def _row(column: QVBoxLayout, title: str) -> QHBoxLayout:
        label = QLabel(title)
        label.setObjectName("tiny")
        column.addWidget(label)
        row = QHBoxLayout()
        row.setSpacing(SPACE_S)
        column.addLayout(row)
        return row
