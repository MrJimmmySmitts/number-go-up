"""The Adventurer's Board (Qt): daily tasks, weekly duties and challenges in one panel.

A switch in the heading picks the view. Each view is built the first time it's
shown, and only the one showing is redrawn; the others catch up when picked.
Each board remembers its view under its own name, so copies of the board can
show different views side by side.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QStackedWidget, QWidget

from numbergoup.square.stored import BOARD_VIEWS
from numbergoup.ui_qt.gallery.board import GalleryBoard
from numbergoup.ui_qt.gallery.challenges import ChallengeStrip
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.transitions import changing

if TYPE_CHECKING:
    from numbergoup.ui_qt.gallery.task_card import TaskCard
    from numbergoup.ui_qt.host import BoardHost

VIEW_NAMES = dict(zip(BOARD_VIEWS, ("Daily", "Weekly", "Challenges"), strict=True))
"""Each view's key, and the name its switch shows."""
DEFAULT_VIEW = "daily"
VIEW_TIPS = {
    "daily": "Today's daily tasks",
    "duties": "This week's duties, each on its day",
    "challenges": "Today's challenges: a fresh set to try",
}
View = GalleryBoard | ChallengeStrip


def view_setting(name: str) -> str:
    """Return the setting that remembers which view the board ``name`` shows."""
    return f"board.{name}.view"


def first_view(name: str) -> str:
    """Return the view a board shows before one's picked: the one it's named after, if any.

    A board converted from one of the old task panels is named after it, so it
    opens as that panel did.
    """
    return name if name in VIEW_NAMES else DEFAULT_VIEW


class ViewSwitch(QWidget):
    """The board's view switch: Daily, Weekly and Challenges, one of them on."""

    chosen = Signal(str)

    def __init__(self, current: str, parent: QWidget | None = None) -> None:
        """Make the switch with ``current`` on."""
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self._group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in VIEW_NAMES.items():
            button = QPushButton(label)
            button.setToolTip(VIEW_TIPS[key])
            button.setCheckable(True)
            set_kind(button, kind="choice", size="small")
            button.clicked.connect(functools.partial(self._clicked, key))
            self._group.addButton(button)
            row.addWidget(button)
            self.buttons[key] = button
        self.show_view(current)

    def show_view(self, key: str) -> None:
        """Turn ``key``'s button on."""
        self.buttons[key].setChecked(True)

    def _clicked(self, key: str, _checked: bool = False) -> None:
        self.chosen.emit(key)


class AdventurersBoard(QStackedWidget):
    """One Adventurer's Board: a view of the tasks, switched from its heading."""

    def __init__(self, host: BoardHost, name: str, parent: QWidget | None = None) -> None:
        """Build the board placed as ``name``, on the view it last showed."""
        super().__init__(parent)
        self.host = host
        self.name = name
        self.views: dict[str, View] = {}
        self._switches: list[ViewSwitch] = []
        self._stale: set[str] = set()
        self._fit: tuple[bool, bool] | None = None
        stored = host.book.setting(view_setting(name), first_view(name))
        self.view_key = stored if stored in VIEW_NAMES else first_view(name)
        self._show(self.view_key)

    @property
    def view(self) -> View:
        """Return the view showing now."""
        return self.views[self.view_key]

    def cards(self) -> list[TaskCard]:
        """Return the cards showing now."""
        return self.view.cards()

    def show_view(self, key: str) -> None:
        """Switch to the view ``key`` and remember it."""
        if key not in VIEW_NAMES:
            return
        self._show(key)
        self.host.call(self.host.book.set_setting, view_setting(self.name), key)

    def _show(self, key: str) -> None:
        if key not in self.views:
            self.views[key] = self._build(key)
        elif key in self._stale:
            self.views[key].refresh()
        self._stale.discard(key)
        self.view_key = key
        with changing(self):
            self.setCurrentWidget(self.views[key])
        for switch in self._switches:
            switch.show_view(key)

    def _build(self, key: str) -> View:
        view: View = (
            ChallengeStrip(self.host) if key == "challenges" else GalleryBoard(self.host, key)
        )
        switch = ViewSwitch(key)
        switch.chosen.connect(self.show_view)
        self._switches.append(switch)
        view.show_in_heading(switch)
        if self._fit is not None:
            view.fit_to(short=self._fit[0], narrow=self._fit[1])
        self.addWidget(view)
        return view

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        self._fit = (short, narrow)
        for view in self.views.values():
            view.fit_to(short=short, narrow=narrow)

    def refresh_main_quest(self) -> None:
        """Redraw the Main Quest's strip, if the daily view has been built."""
        daily = self.views.get(DEFAULT_VIEW)
        if isinstance(daily, GalleryBoard) and daily.main_quest is not None:
            daily.main_quest.refresh()

    def refresh(self) -> None:
        """Redraw the view showing; the others are redrawn when they're next shown."""
        self.view.refresh()
        self._stale.update(key for key in self.views if key != self.view_key)
