"""The Forge's page: pick a metal, then strike five times while the band glows.

It's opened from the Taproom (its Forge card) and goes back there with Back
or Esc. Space starts a round and strikes; so does clicking the anvil.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QHideEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from numbergoup.games.forge import STRIKES, Metal, Round
from numbergoup.service.forge import ForgeState
from numbergoup.ui_qt.games.forge.anvil import Anvil
from numbergoup.ui_qt.games.forge.look import (
    FORGE_ICON,
    METAL_ICONS,
    STRIKE_STATES,
    STRIKE_WORDS,
    metal_text,
    piece_text,
)
from numbergoup.ui_qt.games.taproom.look import fittings_text
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import ForgeHost

METAL_SETTING = "forge.metal"
SPOILED = "Spoiled: too many misses, so nothing was kept. Try again!"


class ForgePage(QWidget):
    """The Forge, full size."""

    def __init__(self, host: ForgeHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or the Forge changes."""
        super().__init__(parent)
        self.host = host
        self.round: Round | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # so Space reaches the page
        stored = host.book.setting(METAL_SETTING, Metal.IRON.key)
        self.metal = Metal.from_key(stored) or Metal.IRON
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_forge())
        top.addWidget(self.back)
        title = QLabel(f"{FORGE_ICON} The Forge")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        self.fittings = QLabel("")
        self.fittings.setObjectName("strong")
        top.addWidget(self.fittings)
        outer.addLayout(top)

        summary = QFrame()
        summary.setObjectName("card")
        row = QHBoxLayout(summary)
        row.setContentsMargins(22, 14, 22, 14)
        row.setSpacing(24)
        facts = QVBoxLayout()
        facts.setSpacing(2)
        self.might_text = QLabel("")
        self.might_text.setObjectName("strong")
        facts.addWidget(self.might_text)
        self.today_text = QLabel("")
        self.today_text.setObjectName("small")
        facts.addWidget(self.today_text)
        row.addLayout(facts, 1)
        picker = QHBoxLayout()
        picker.setSpacing(6)
        label = QLabel("Metal:")
        label.setObjectName("small")
        picker.addWidget(label)
        self._metal_group = QButtonGroup(self)
        self.metal_buttons: dict[Metal, QPushButton] = {}
        for metal in Metal:
            button = QPushButton(f"{METAL_ICONS[metal]} {metal.label}")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            set_kind(button, kind="choice")
            button.clicked.connect(lambda _checked=False, metal=metal: self.choose(metal))
            self._metal_group.addButton(button)
            self.metal_buttons[metal] = button
            picker.addWidget(button)
        row.addLayout(picker)
        outer.addWidget(summary)

        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(28, 22, 28, 22)
        box.setSpacing(14)
        head = QHBoxLayout()
        self.heading = QLabel("")
        self.heading.setObjectName("heading")
        head.addWidget(self.heading)
        head.addStretch(1)
        self.pips: list[QLabel] = []
        for _ in range(STRIKES):
            pip = QLabel("")
            pip.setObjectName("strikePip")
            pip.setFixedSize(18, 18)
            set_kind(pip, score="none")
            head.addWidget(pip)
            self.pips.append(pip)
        box.addLayout(head)
        self.anvil = Anvil(host.colours)
        self.anvil.struck.connect(self.act)
        box.addWidget(self.anvil)
        bottom = QHBoxLayout()
        self.result = QLabel("")
        self.result.setObjectName("small")
        self.result.setWordWrap(True)
        bottom.addWidget(self.result, 1)
        self.action = QPushButton("")
        set_kind(self.action, kind="primary")
        self.action.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Space strikes, not clicks
        self.action.clicked.connect(lambda _checked=False: self.act())
        bottom.addWidget(self.action)
        box.addLayout(bottom)
        outer.addWidget(card)
        hint = QLabel(
            "Strike while the marker is in the glowing band: the bright centre scores double."
            " Five strikes make a piece; better pieces make more fittings for the Taproom's"
            " upgrades. Might widens the band, keeps more pieces a day and unlocks metals."
        )
        hint.setObjectName("faint")
        hint.setWordWrap(True)
        outer.addWidget(hint)
        outer.addStretch(1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_forge)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.act)
        self._show_round()

    # ----- the round -----

    def act(self) -> None:
        """Start a round, or strike in the one going."""
        if self.round is None or self.round.done:
            self.start()
        else:
            self.strike()

    def start(self) -> None:
        """Start a round with the chosen metal."""
        round_ = self.host.call(self.host.book.forge.new_round, self.metal)
        if round_ is None:
            return
        self.round = round_
        self.result.setText("")
        self.anvil.start(round_)
        self._show_round()

    def strike(self, position: float | None = None) -> None:
        """Strike at ``position`` (by default, wherever the marker is now)."""
        round_ = self.round
        if round_ is None or round_.done:
            return
        scored = round_.strike(self.anvil.position() if position is None else position)
        self.anvil.flash(scored)
        self.result.setText(STRIKE_WORDS[scored])
        if round_.done:
            self.anvil.stop()
            self._finish(round_)
        self._show_round()

    def _finish(self, round_: Round) -> None:
        quality = round_.quality
        if quality is None:
            self.result.setText(SPOILED)
            return
        state = self.host.call(self.host.book.forge.state)
        if state is not None and state.practice:
            self.result.setText(
                f"Practice: a {quality.label.lower()} piece. Today's pieces are made;"
                " come back tomorrow to keep more."
            )
            return
        fittings = self.host.call(self.host.book.forge.keep, round_.metal, quality)
        if fittings is not None:
            text = piece_text(round_.metal, quality, fittings)
            self.result.setText(text)
            self.host.say(f"Forged! {text}")

    def _show_round(self) -> None:
        round_ = self.round
        scores = round_.scores if round_ is not None else []
        for index, pip in enumerate(self.pips):
            set_kind(pip, score=STRIKE_STATES[scores[index]] if index < len(scores) else "none")
        going = round_ is not None and not round_.done
        if going and round_ is not None:
            self.heading.setText(f"{round_.metal.label}: strike {len(scores) + 1} of {STRIKES}")
            self.action.setText("Strike (Space)")
        else:
            self.heading.setText(
                f"{METAL_ICONS[self.metal]} Ready to work {self.metal.label.lower()}"
            )
            self.action.setText("Forge again (Space)" if round_ is not None else "Start (Space)")
        for button in self.metal_buttons.values():
            button.setDisabled(going or button.property("locked") is True)

    # ----- the page -----

    def choose(self, metal: Metal) -> None:
        """Make ``metal`` the one rounds use (remembered on this device)."""
        if self.round is not None and not self.round.done:
            return
        self.metal = metal
        self.host.call(self.host.book.set_setting, METAL_SETTING, metal.key)
        self.refresh()

    def opened(self) -> None:
        """Show the latest, now the page is in view (it takes the focus, so Space strikes)."""
        self.refresh()
        self.setFocus()

    def refresh(self) -> None:
        """Show the latest Might, pieces and fittings (a round going on is left alone)."""
        state = self.host.call(self.host.book.forge.state)
        if state is None:
            return
        unlocked = {m.metal for m in state.metals if m.reason is None}
        if self.metal not in unlocked:
            self.metal = Metal.IRON
        for metal_state in state.metals:
            button = self.metal_buttons[metal_state.metal]
            button.setProperty("locked", metal_state.reason is not None)
            button.setChecked(metal_state.metal is self.metal)
            tip = metal_text(metal_state.metal)
            button.setToolTip(f"{tip} {metal_state.reason}" if metal_state.reason else tip)
        self.fittings.setText(fittings_text(state.fittings))
        self.might_text.setText(
            f"Might level {state.might_level}  ·  the band is {state.band_width:.0%} of the anvil"
        )
        self.today_text.setText(self._today_text(state))
        self._show_round()

    @staticmethod
    def _today_text(state: ForgeState) -> str:
        if state.practice:
            return (
                f"Today's {state.daily_pieces} pieces are made: "
                "rounds are practice until tomorrow."
            )
        return f"Pieces kept today: {state.made_today} of {state.daily_pieces}."

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt's name
        """Put the hammer down when the page is left: a round going on is dropped."""
        if self.round is not None and not self.round.done:
            self.round = None
            self.anvil.round = None
            self.result.setText("")
        self.anvil.stop()
        self._show_round()
        super().hideEvent(event)
