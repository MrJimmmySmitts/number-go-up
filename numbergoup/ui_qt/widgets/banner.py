"""A panel's banner (Qt): its title band, tinted with the theme's highlight.

Every Town Square panel opens with one: the title row sits on a flat band of the
panel's colour mixed with the highlight, over a line in the highlight. The panel's
own content goes in the body layout under it.
"""

from __future__ import annotations

from PySide6.QtWidgets import QBoxLayout, QFrame, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from numbergoup.design import SPACE_S, SPACE_XL, SPACE_XS


def with_banner(panel: QWidget, body: QBoxLayout) -> QHBoxLayout:
    """Give ``panel`` a banner over ``body``, and return the banner's row for its title.

    The banner takes the room the title row had, so ``body`` starts a small gap under
    it, and a panel grows only by the banner's own thin padding.
    """
    outer = QVBoxLayout(panel)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    band = QFrame()
    band.setObjectName("banner")
    # Only as tall as its title: a panel's spare height goes to its body, never the band.
    band.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    row = QHBoxLayout(band)
    row.setContentsMargins(SPACE_XL, SPACE_XS, SPACE_XL, SPACE_XS)
    row.setSpacing(SPACE_S)
    outer.addWidget(band)
    margins = body.contentsMargins()
    margins.setTop(SPACE_S)
    body.setContentsMargins(margins)
    outer.addLayout(body, 1)
    return row
