"""The Observatory's page: pick a constellation, then join its stars to match the sketch.

It's opened from the Taproom (its Observatory card) and goes back there with
Back or Esc. Space starts the tracing over. A finished tracing is charted (one
a night), and each charted constellation blesses the Taproom's takings.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.games.observatory import Constellation, Tracing
from numbergoup.service.observatory import ConstellationState, ObservatoryState
from numbergoup.ui_qt.games.observatory.look import (
    CHARTED,
    HIDDEN,
    OBSERVATORY_ICON,
    STAR,
    charted_text,
    count_text,
    lines_text,
)
from numbergoup.ui_qt.games.observatory.sky import SKETCH_SIZE, Sketch, Sky
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ObservatoryHost


def _card(spacing: int = 12) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    box = QVBoxLayout(card)
    box.setContentsMargins(22, 18, 22, 18)
    box.setSpacing(spacing)
    return card, box


def _label(text: str, name: str, *, wrap: bool = False) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


class ObservatoryPage(QWidget):
    """The Observatory, full size."""

    def __init__(self, host: ObservatoryHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or the Observatory changes."""
        super().__init__(parent)
        self.host = host
        self.tracing: Tracing | None = None
        self.state: ObservatoryState | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_observatory())
        top.addWidget(self.back)
        top.addWidget(_label(f"{OBSERVATORY_ICON} The Observatory", "pageTitle"))
        top.addStretch(1)
        self.count = _label("", "strong")
        top.addWidget(self.count)
        outer.addLayout(top)

        summary, facts = _card(2)
        self.spirit_text = _label("", "strong")
        facts.addWidget(self.spirit_text)
        self.tonight_text = _label("", "small")
        facts.addWidget(self.tonight_text)
        outer.addWidget(summary)

        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(self._build_list(), 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self._build_sky(), 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self._build_sketch(), 0, Qt.AlignmentFlag.AlignTop)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addWidget(
            _label(
                "Find the sketched shape among the stars: click a star, then another to join"
                " them. Lines that belong stay lit. Spirit reveals more of the sky; one"
                " constellation can be charted a night, and each blesses the Taproom's takings.",
                "faint",
                wrap=True,
            )
        )
        outer.addStretch(1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_observatory)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.start_over)
        self._show_tracing()

    def _build_list(self) -> QFrame:
        card, box = _card(6)
        box.addWidget(_label("Constellations", "heading"))
        self._group = QButtonGroup(self)
        self.buttons: dict[Constellation, QPushButton] = {}
        for constellation in Constellation:
            button = QPushButton(constellation.label)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            set_kind(button, kind="choice")
            button.clicked.connect(
                lambda _checked=False, constellation=constellation: self.choose(constellation)
            )
            self._group.addButton(button)
            self.buttons[constellation] = button
            box.addWidget(button)
        return card

    def _build_sky(self) -> QFrame:
        card, box = _card()
        head = QHBoxLayout()
        self.heading = _label("", "heading")
        head.addWidget(self.heading)
        head.addStretch(1)
        self.lines = _label("", "small")
        head.addWidget(self.lines)
        box.addLayout(head)
        self.sky = Sky()
        self.sky.joined.connect(self.join)
        box.addWidget(self.sky)
        bottom = QHBoxLayout()
        self.result = _label("", "small", wrap=True)
        bottom.addWidget(self.result, 1)
        self.action = QPushButton("Start over (Space)")
        set_kind(self.action, kind="secondary")
        self.action.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.action.clicked.connect(lambda _checked=False: self.start_over())
        bottom.addWidget(self.action)
        box.addLayout(bottom)
        return card

    def _build_sketch(self) -> QFrame:
        card, box = _card()
        box.addWidget(_label("The sketch", "heading"))
        self.sketch = Sketch()
        box.addWidget(self.sketch)
        self.blessing = _label("", "small", wrap=True)
        self.blessing.setFixedWidth(SKETCH_SIZE[0])
        box.addWidget(self.blessing)
        return card

    # ----- tracing -----

    def choose(self, constellation: Constellation) -> None:
        """Start tracing ``constellation`` (if Spirit has revealed it)."""
        tracing = self.host.call(self.host.book.observatory.trace, constellation)
        if tracing is not None:
            self.tracing = tracing
            self.result.setText("")
        self._show_tracing()

    def start_over(self) -> None:
        """Clear the lines drawn, to trace the same constellation again."""
        if self.tracing is not None:
            self.tracing = Tracing(self.tracing.constellation)
            self.result.setText("")
            self._show_tracing()

    def join(self, a: int, b: int) -> None:
        """Join stars ``a`` and ``b``: the line stays if it belongs."""
        tracing = self.tracing
        if tracing is None or tracing.done:
            return
        if not tracing.join(a, b):
            self.sky.miss(a, b)
            return
        self.sky.hit(b)
        if tracing.done:
            self._finish(tracing)
        self._show_tracing()

    def _finish(self, tracing: Tracing) -> None:
        constellation = tracing.constellation
        state = self.host.call(self.host.book.observatory.state)
        if state is None:
            return
        if any(c.constellation is constellation and c.charted for c in state.constellations):
            self.result.setText("Traced again, just for the calm of it.")
            return
        if state.charted_tonight:
            self.result.setText(
                "Traced! Tonight's constellation is already charted;"
                f" {constellation.label} can be charted tomorrow."
            )
            return
        charted = self.host.call(self.host.book.observatory.chart, tracing)
        if charted is not None:
            text = charted_text(charted)
            self.result.setText(text)
            self.host.say(f"Charted! {text}")
            self.refresh()

    def _show_tracing(self) -> None:
        tracing = self.tracing
        self.sky.show_tracing(tracing)
        self.sketch.show_constellation(tracing.constellation if tracing is not None else None)
        self.action.setEnabled(tracing is not None and bool(tracing.drawn))
        if tracing is None:
            self.heading.setText(f"{STAR} Choose a constellation")
            self.lines.setText("")
            self.blessing.setText("")
            return
        constellation = tracing.constellation
        self.heading.setText(f"{STAR} {constellation.label}")
        self.lines.setText(lines_text(tracing))
        self.blessing.setText(f"Charting it blesses the Taproom: {constellation.blessing}.")
        self.buttons[constellation].setChecked(True)

    # ----- the page -----

    def opened(self) -> None:
        """Show the latest, now the page is in view."""
        self.refresh()
        self.setFocus()

    def refresh(self) -> None:
        """Show the latest Spirit and star chart (a tracing under way is left alone)."""
        state = self.host.call(self.host.book.observatory.state)
        if state is None:
            return
        self.state = state
        for item in state.constellations:
            self._show_button(item)
        self.count.setText(count_text(state.charted, len(state.constellations)))
        self.spirit_text.setText(
            f"Spirit level {state.spirit_level}"
            f"  ·  {sum(1 for c in state.constellations if c.hidden is None)}"
            f" of {len(state.constellations)} constellations in view"
        )
        self.tonight_text.setText(
            "Tonight's constellation is charted: trace any for the calm of it, and chart"
            " the next tomorrow."
            if state.charted_tonight
            else "One constellation can be charted tonight."
        )
        if self.tracing is None:
            self.tracing = self._first(state)
        self._show_tracing()

    def _show_button(self, item: ConstellationState) -> None:
        button = self.buttons[item.constellation]
        if item.hidden is not None:
            button.setText(f"{HIDDEN} Hidden")
            button.setToolTip(item.hidden)
        else:
            mark = f"{CHARTED} " if item.charted else ""
            button.setText(f"{mark}{item.constellation.label}")
            button.setToolTip(f"Charting it: {item.constellation.blessing}.")
        button.setEnabled(item.hidden is None)

    @staticmethod
    def _first(state: ObservatoryState) -> Tracing | None:
        """Return a tracing of the first constellation in view still to chart (or charted)."""
        in_view = [c for c in state.constellations if c.hidden is None]
        waiting = [c for c in in_view if not c.charted] or in_view
        return Tracing(waiting[0].constellation) if waiting else None
