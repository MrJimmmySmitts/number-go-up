"""The Adventurers' board's page: pick a destination, then choose the way at each stop.

It's opened from the Taproom (the board's card) and goes back there with Back
or Esc. Space sets out (or starts the next trip); 1 takes the sure way and 2
the bold one. Turning back mid-trip costs nothing.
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

from numbergoup.games.adventurers import Destination, Trip
from numbergoup.service.adventurers import BoardState
from numbergoup.ui_qt.games.adventurers.look import (
    BOARD_ICON,
    CHRONICLE_ICON,
    DESTINATION_ICONS,
    bold_text,
    destination_text,
    journey_text,
    sure_text,
)
from numbergoup.ui_qt.games.taproom.look import trophies_text
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import AdventurersHost

DESTINATION_SETTING = "adventurers.destination"
EMPTY_CHRONICLE = "No trips yet: the first one kept starts the chronicle."


def _card(spacing: int = 12) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    box = QVBoxLayout(card)
    box.setContentsMargins(24, 18, 24, 18)
    box.setSpacing(spacing)
    return card, box


def _label(text: str, name: str, *, wrap: bool = False) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


class AdventurersPage(QWidget):
    """The Adventurers' board, full size."""

    def __init__(self, host: AdventurersHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or the board changes."""
        super().__init__(parent)
        self.host = host
        self.trip: Trip | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # so the keys reach the page
        stored = host.book.setting(DESTINATION_SETTING, Destination.MILL.key)
        self.destination = Destination.from_key(stored) or Destination.MILL
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_adventurers())
        top.addWidget(self.back)
        top.addWidget(_label(f"{BOARD_ICON} The Adventurers' board", "pageTitle"))
        top.addStretch(1)
        self.trophies = _label("", "strong")
        top.addWidget(self.trophies)
        outer.addLayout(top)

        outer.addWidget(self._build_summary())
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(self._build_trip(), 3, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self._build_chronicle(), 2, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(row)
        outer.addWidget(
            _label(
                "Set out with a party of patrons and choose the way at each stop: the sure way"
                " always finds a trophy; the bold way finds two, or none. Trophies pay for"
                " the Taproom's upgrades. Kinship opens further destinations, brings more"
                " luck and keeps more trips a day.",
                "faint",
                wrap=True,
            )
        )
        outer.addStretch(1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_adventurers)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.set_out)
        QShortcut(QKeySequence(Qt.Key.Key_1), self, lambda: self.choose(bold=False))
        QShortcut(QKeySequence(Qt.Key.Key_2), self, lambda: self.choose(bold=True))
        self._show_trip()

    def _build_summary(self) -> QFrame:
        summary = QFrame()
        summary.setObjectName("card")
        row = QHBoxLayout(summary)
        row.setContentsMargins(22, 14, 22, 14)
        row.setSpacing(24)
        facts = QVBoxLayout()
        facts.setSpacing(2)
        self.kinship_text = _label("", "strong")
        facts.addWidget(self.kinship_text)
        self.today_text = _label("", "small")
        facts.addWidget(self.today_text)
        row.addLayout(facts, 1)
        picker = QHBoxLayout()
        picker.setSpacing(6)
        picker.addWidget(_label("Destination:", "small"))
        self._group = QButtonGroup(self)
        self.destination_buttons: dict[Destination, QPushButton] = {}
        for destination in Destination:
            button = QPushButton(f"{DESTINATION_ICONS[destination]} {destination.label}")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            set_kind(button, kind="choice")
            button.clicked.connect(
                lambda _checked=False, destination=destination: self.pick(destination)
            )
            self._group.addButton(button)
            self.destination_buttons[destination] = button
            picker.addWidget(button)
        row.addLayout(picker)
        return summary

    def _build_trip(self) -> QFrame:
        card, box = _card()
        head = QHBoxLayout()
        self.heading = _label("", "heading")
        head.addWidget(self.heading)
        head.addStretch(1)
        self.found = _label("", "small")
        head.addWidget(self.found)
        box.addLayout(head)
        self.story = _label("", "small", wrap=True)
        box.addWidget(self.story)
        self.prompt = _label("", "strong", wrap=True)
        box.addWidget(self.prompt)
        self.sure = QPushButton("")
        self.bold = QPushButton("")
        for button, bold in ((self.sure, False), (self.bold, True)):
            set_kind(button, kind="secondary")
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, bold=bold: self.choose(bold=bold))
            box.addWidget(button)
        bottom = QHBoxLayout()
        self.result = _label("", "small", wrap=True)
        bottom.addWidget(self.result, 1)
        self.action = QPushButton("")
        set_kind(self.action, kind="primary")
        self.action.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.action.clicked.connect(lambda _checked=False: self.act())
        bottom.addWidget(self.action)
        box.addLayout(bottom)
        return card

    def _build_chronicle(self) -> QFrame:
        card, box = _card(8)
        box.addWidget(_label(f"{CHRONICLE_ICON} The chronicle", "heading"))
        self.chronicle = _label(EMPTY_CHRONICLE, "small", wrap=True)
        box.addWidget(self.chronicle)
        return card

    # ----- the trip -----

    @property
    def travelling(self) -> bool:
        """Return whether a trip is under way (set out and not yet over)."""
        return self.trip is not None and not self.trip.done

    def act(self) -> None:
        """Set out, or turn back from the trip under way."""
        if self.travelling:
            self.turn_back()
        else:
            self.set_out()

    def set_out(self) -> None:
        """Start a trip to the chosen destination (unless one is under way)."""
        if self.travelling:
            return
        trip = self.host.call(self.host.book.adventurers.new_trip, self.destination)
        if trip is None:
            return
        self.trip = trip
        self.result.setText("")
        self._show_trip()

    def turn_back(self) -> None:
        """Drop the trip under way (nothing is lost: trips cost nothing)."""
        if self.travelling:
            self.trip = None
            self.result.setText("The party turned for home. Set out again whenever you like.")
            self._show_trip()

    def choose(self, *, bold: bool) -> None:
        """Take the sure or the bold way at the stop the party is at."""
        trip = self.trip
        if trip is None or trip.choose(bold=bold) is None:
            return
        if trip.done:
            self._finish(trip)
        self._show_trip()

    def _finish(self, trip: Trip) -> None:
        state = self.host.call(self.host.book.adventurers.state)
        if state is not None and state.practice:
            self.result.setText(
                f"Practice: {trophies_text(trip.trophies)} found. Today's trips are done;"
                " come back tomorrow for more trophies."
            )
            return
        trophies = self.host.call(self.host.book.adventurers.keep, trip)
        if trophies is not None:
            text = f"Home from {trip.destination.label} with {trophies_text(trophies)}."
            self.result.setText(text)
            self.host.say(text)
            self.refresh()

    def _show_trip(self) -> None:
        trip = self.trip
        scene = trip.scene if trip is not None else None
        for button in (self.sure, self.bold):
            button.setVisible(scene is not None)
        self.prompt.setVisible(scene is not None)
        if scene is not None:
            self.prompt.setText(scene.prompt)
            self.sure.setText(sure_text(scene.sure))
            self.bold.setText(bold_text(scene.bold))
        if trip is None:
            icon = DESTINATION_ICONS[self.destination]
            self.heading.setText(f"{icon} Ready for {self.destination.label}")
            self.found.setText("")
            self.story.setText("")
            self.action.setText("Set out (Space)")
        else:
            stop = min(len(trip.outcomes) + 1, len(trip.scenes))
            where = f"stop {stop} of {len(trip.scenes)}" if self.travelling else "home again"
            icon = DESTINATION_ICONS[trip.destination]
            self.heading.setText(f"{icon} {trip.destination.label}: {where}")
            self.found.setText(trophies_text(trip.trophies))
            self.story.setText("\n".join(trip.story))
            self.action.setText("Turn back" if self.travelling else "Next trip (Space)")
        for button in self.destination_buttons.values():
            button.setDisabled(self.travelling or button.property("locked") is True)

    # ----- the page -----

    def pick(self, destination: Destination) -> None:
        """Make ``destination`` the one trips go to (remembered on this device)."""
        if self.travelling:
            return
        self.destination = destination
        self.host.call(self.host.book.set_setting, DESTINATION_SETTING, destination.key)
        self.refresh()

    def opened(self) -> None:
        """Show the latest, now the page is in view (it takes the focus, for the keys)."""
        self.refresh()
        self.setFocus()

    def refresh(self) -> None:
        """Show the latest Kinship, trips, trophies and chronicle (a trip is left alone)."""
        state = self.host.call(self.host.book.adventurers.state)
        if state is None:
            return
        open_ = {d.destination for d in state.destinations if d.reason is None}
        if self.destination not in open_:
            self.destination = Destination.MILL
        for item in state.destinations:
            button = self.destination_buttons[item.destination]
            button.setProperty("locked", item.reason is not None)
            button.setChecked(item.destination is self.destination)
            tip = destination_text(item.destination)
            button.setToolTip(f"{tip} {item.reason}" if item.reason else tip)
        self.trophies.setText(trophies_text(state.trophies))
        self.kinship_text.setText(
            f"Kinship level {state.kinship_level}  ·  bold ways come off"
            f" {state.luck:.0%} of the time"
        )
        self.today_text.setText(self._today_text(state))
        self.chronicle.setText(
            "\n\n".join(journey_text(j) for j in state.chronicle) or EMPTY_CHRONICLE
        )
        self._show_trip()

    @staticmethod
    def _today_text(state: BoardState) -> str:
        if state.practice:
            return f"Today's {state.daily_trips} trips are done: more are practice until tomorrow."
        return f"Trips kept today: {state.kept_today} of {state.daily_trips}."
