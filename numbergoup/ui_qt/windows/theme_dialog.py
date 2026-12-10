"""The Theme window (Qt): night or day, and the base the lamplight falls on.

A choice takes effect at once, so the window behind shows what it looks like; the
window then restyles itself in the new colours.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QEnterEvent, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import (
    BODY_SMALL,
    CORNER_M,
    CORNER_S,
    LABEL_LARGE,
    SPACE_L,
    SPACE_M,
    SPACE_S,
    SPACE_XL,
    SPACE_XS,
    roles,
)
from numbergoup.palette import Base, base_of, is_light, theme
from numbergoup.ui_qt.style import set_kind, stylesheet

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ThemeHost

TITLE = "Theme"
NIGHT = "☾  Lamplight · night"
DAY = "☀  Parchment · day"
INTRO = "Every theme is lit by the same amber lamp. Pick the time and what it falls on."
SWATCH = QSize(176, 136)
PREVIEW_HEIGHT = 72


def _draw_preview(painter: QPainter, area: QRectF, shown: Palette) -> None:
    """Draw a tiny window in ``shown``: a panel with two lines of text and a lamp-lit bar."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(shown.bg))
    painter.drawRoundedRect(area, CORNER_S, CORNER_S)
    panel = area.adjusted(SPACE_M, SPACE_M, -SPACE_M, -SPACE_S)
    painter.setBrush(QColor(shown.surface))
    painter.setPen(QPen(QColor(shown.border), 1))
    painter.drawRoundedRect(panel, CORNER_S, CORNER_S)
    painter.setPen(Qt.PenStyle.NoPen)
    left, width = panel.left() + SPACE_S, panel.width() - 2 * SPACE_S
    painter.setBrush(QColor(shown.text))
    painter.drawRoundedRect(QRectF(left, panel.top() + SPACE_S, width * 0.55, SPACE_XS), 2, 2)
    painter.setBrush(QColor(shown.muted))
    painter.drawRoundedRect(QRectF(left, panel.top() + SPACE_L, width * 0.4, SPACE_XS), 2, 2)
    bar = QRectF(left, panel.bottom() - SPACE_M, width, SPACE_S - 2)
    painter.setBrush(QColor(shown.track))
    painter.drawRoundedRect(bar, 3, 3)
    painter.setBrush(QColor(shown.primary))
    painter.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * 0.62, bar.height()), 3, 3)


class BaseSwatch(QAbstractButton):
    """One base to pick: a small picture of it in the current light, with its name."""

    def __init__(self, base: Base, *, dark: bool, chrome: Palette) -> None:
        """Show ``base`` at night (``dark``) or by day, labelled in ``chrome``'s colours."""
        super().__init__()
        self.base = base
        self.dark = dark
        self.chrome = chrome
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(SWATCH)
        self.setToolTip(f"{base.label}: {base.blurb}")
        self.setAccessibleName(f"{base.label} base")

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the base's window, a panel, a lamp-lit bar and a line of text, then the name."""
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
        _draw_preview(painter, preview, theme(self.base, dark=self.dark))

        name_top = preview.bottom() + SPACE_S
        font = QFont(self.font())
        font.setPixelSize(LABEL_LARGE.size)
        font.setWeight(QFont.Weight(LABEL_LARGE.weight))
        painter.setFont(font)
        painter.setPen(QColor(chrome.accent_text if self.isChecked() else chrome.text))
        painter.drawText(
            QRectF(whole.left() + SPACE_M, name_top, whole.width() - 2 * SPACE_M, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.base.label,
        )
        font.setPixelSize(BODY_SMALL.size)
        font.setWeight(QFont.Weight(BODY_SMALL.weight))
        painter.setFont(font)
        painter.setPen(QColor(chrome.muted))
        painter.drawText(
            QRectF(whole.left() + SPACE_M, name_top + 20, whole.width() - 2 * SPACE_M, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.base.blurb,
        )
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
    """Choose night or day, and one of the bases; each choice shows at once."""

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
        self.night: QPushButton
        self.day: QPushButton
        self.swatches: dict[Base, BaseSwatch] = {}
        self._fill()

    @property
    def chosen(self) -> tuple[Base, bool]:
        """Return the base shown, and whether it's night (from the theme, not the buttons)."""
        palette = self.host.colours
        return base_of(palette), not is_light(palette)

    def choose(self, base: Base | None = None, *, dark: bool | None = None) -> None:
        """Switch to ``base`` and/or night (``dark``), keeping whatever isn't given."""
        current_base, current_dark = self.chosen
        base = current_base if base is None else base
        dark = current_dark if dark is None else dark
        if (base, dark) == (current_base, current_dark):
            return
        self.host.set_theme(base, dark=dark)
        self._fill()

    def _fill(self) -> None:
        palette = self.host.colours
        dark = not is_light(palette)
        self.setStyleSheet(
            stylesheet(palette)
            + f" QDialog#page {{ background: {palette.surface}; }}"
            + f' QPushButton[kind="choice"]:checked {{ background: {palette.primary};'
            + f" color: {palette.on_primary}; border: 1px solid {palette.primary}; }}"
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

        light = QLabel("Light")
        light.setObjectName("tiny")
        column.addWidget(light)
        modes = QHBoxLayout()
        modes.setSpacing(SPACE_S)
        group = QButtonGroup(content)
        self.night = self._mode_button(NIGHT, on=dark, group=group)
        self.night.clicked.connect(lambda _checked=False: self.choose(dark=True))
        self.day = self._mode_button(DAY, on=not dark, group=group)
        self.day.clicked.connect(lambda _checked=False: self.choose(dark=False))
        modes.addWidget(self.night)
        modes.addWidget(self.day)
        modes.addStretch(1)
        column.addLayout(modes)

        bases = QLabel("Base")
        bases.setObjectName("tiny")
        column.addWidget(bases)
        grid = QGridLayout()
        grid.setSpacing(SPACE_M)
        self.swatches = {}
        for index, base in enumerate(Base):
            swatch = BaseSwatch(base, dark=dark, chrome=palette)
            swatch.setChecked(base is base_of(palette))
            swatch.clicked.connect(lambda _checked=False, b=base: self.choose(b))
            self.swatches[base] = swatch
            grid.addWidget(swatch, index // 3, index % 3)
        column.addLayout(grid)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close = QPushButton("Done")
        set_kind(close, kind="primary")
        close.setDefault(True)
        close.clicked.connect(lambda _checked=False: self.accept())
        close_row.addWidget(close)
        column.addLayout(close_row)

    @staticmethod
    def _mode_button(text: str, *, on: bool, group: QButtonGroup) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind="choice")
        button.setCheckable(True)
        button.setChecked(on)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        group.addButton(button)
        return button
