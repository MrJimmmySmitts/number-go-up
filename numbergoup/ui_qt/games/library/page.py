"""The Library's page: pick a tome, then slide the blocks into order.

It's opened from the Taproom (its Library card) and goes back there with Back
or Esc. Click a block in line with the gap to slide it, or use the arrow keys;
Space starts the next puzzle. A puzzle being solved waits while you're away.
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

from numbergoup.games.library import DOWN, LEFT, RIGHT, UP, Puzzle, Tome
from numbergoup.service.library import LibraryState
from numbergoup.ui_qt.games.library.board import SlideBoard
from numbergoup.ui_qt.games.library.look import (
    LIBRARY_ICON,
    TOME_ICONS,
    moves_text,
    solve_text,
    tome_text,
)
from numbergoup.ui_qt.games.taproom.look import blueprints_text
from numbergoup.ui_qt.style import set_kind

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import LibraryHost

TOME_SETTING = "library.tome"
ARROWS = {Qt.Key.Key_Up: UP, Qt.Key.Key_Down: DOWN, Qt.Key.Key_Left: LEFT, Qt.Key.Key_Right: RIGHT}


class LibraryPage(QWidget):
    """The Library, full size."""

    def __init__(self, host: LibraryHost, parent: QWidget | None = None) -> None:
        """Build the page; call :meth:`refresh` when it's shown or the Library changes."""
        super().__init__(parent)
        self.host = host
        self.puzzle: Puzzle | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # so the arrow keys reach the page
        stored = host.book.setting(TOME_SETTING, Tome.PRIMER.key)
        self.tome = Tome.from_key(stored) or Tome.PRIMER
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.back = QPushButton("‹ The Taproom")
        set_kind(self.back, kind="secondary")
        self.back.setToolTip("Back to the Taproom (Esc)")
        self.back.clicked.connect(lambda _checked=False: host.close_library())
        top.addWidget(self.back)
        title = QLabel(f"{LIBRARY_ICON} The Library")
        title.setObjectName("pageTitle")
        top.addWidget(title)
        top.addStretch(1)
        self.blueprints = QLabel("")
        self.blueprints.setObjectName("strong")
        top.addWidget(self.blueprints)
        outer.addLayout(top)

        summary = QFrame()
        summary.setObjectName("card")
        row = QHBoxLayout(summary)
        row.setContentsMargins(22, 14, 22, 14)
        row.setSpacing(24)
        facts = QVBoxLayout()
        facts.setSpacing(2)
        self.wits_text = QLabel("")
        self.wits_text.setObjectName("strong")
        facts.addWidget(self.wits_text)
        self.today_text = QLabel("")
        self.today_text.setObjectName("small")
        facts.addWidget(self.today_text)
        row.addLayout(facts, 1)
        picker = QHBoxLayout()
        picker.setSpacing(6)
        label = QLabel("Tome:")
        label.setObjectName("small")
        picker.addWidget(label)
        self._tome_group = QButtonGroup(self)
        self.tome_buttons: dict[Tome, QPushButton] = {}
        for tome in Tome:
            button = QPushButton(f"{TOME_ICONS[tome]} {tome.label}")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            set_kind(button, kind="choice")
            button.clicked.connect(lambda _checked=False, tome=tome: self.choose(tome))
            self._tome_group.addButton(button)
            self.tome_buttons[tome] = button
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
        self.moves = QLabel("")
        self.moves.setObjectName("small")
        head.addWidget(self.moves)
        box.addLayout(head)
        self.board = SlideBoard()
        self.board.picked.connect(self.slide)
        box.addWidget(self.board, 0, Qt.AlignmentFlag.AlignHCenter)
        bottom = QHBoxLayout()
        self.result = QLabel("")
        self.result.setObjectName("small")
        self.result.setWordWrap(True)
        bottom.addWidget(self.result, 1)
        self.action = QPushButton("")
        set_kind(self.action, kind="primary")
        self.action.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keys go to the board
        self.action.clicked.connect(lambda _checked=False: self.act())
        bottom.addWidget(self.action)
        box.addLayout(bottom)
        outer.addWidget(card)
        hint = QLabel(
            "Slide the blocks into order, with the gap last: click a block in line with the gap,"
            " or use the arrow keys. Solved puzzles make blueprints for the Taproom's upgrades."
            " Wits unlocks bigger tomes and keeps more solves a day."
        )
        hint.setObjectName("faint")
        hint.setWordWrap(True)
        outer.addWidget(hint)
        outer.addStretch(1)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, host.close_library)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.next_puzzle)
        for key, step in ARROWS.items():
            QShortcut(QKeySequence(key), self, lambda step=step: self.nudge(step))
        self._show_puzzle()

    # ----- the puzzle -----

    @property
    def solving(self) -> bool:
        """Return whether a puzzle is under way (started and not yet solved)."""
        return self.puzzle is not None and not self.puzzle.solved

    def act(self) -> None:
        """Start the next puzzle, or put the one under way back on the shelf."""
        if self.solving:
            self.give_up()
        else:
            self.next_puzzle()

    def next_puzzle(self) -> None:
        """Start a puzzle from the chosen tome (unless one is under way)."""
        if self.solving:
            return
        puzzle = self.host.call(self.host.book.library.new_puzzle, self.tome)
        if puzzle is None:
            return
        self.puzzle = puzzle
        self.result.setText("")
        self._show_puzzle()

    def give_up(self) -> None:
        """Drop the puzzle under way (nothing is lost: puzzles cost nothing)."""
        if self.solving:
            self.puzzle = None
            self.result.setText("Put back on the shelf. Start another whenever you like.")
            self._show_puzzle()

    def slide(self, index: int) -> None:
        """Slide the block at ``index`` towards the gap."""
        if self.puzzle is not None and self.puzzle.slide(index):
            self._moved(self.puzzle)

    def nudge(self, step: tuple[int, int]) -> None:
        """Slide the block that ``step`` (an arrow key) moves into the gap."""
        if self.puzzle is not None and self.puzzle.nudge(step):
            self._moved(self.puzzle)

    def _moved(self, puzzle: Puzzle) -> None:
        if puzzle.solved:
            self._finish(puzzle)
        self._show_puzzle()

    def _finish(self, puzzle: Puzzle) -> None:
        state = self.host.call(self.host.book.library.state)
        if state is not None and state.practice:
            self.result.setText(
                f"Practice: solved in {moves_text(puzzle.moves)}. Today's puzzles are solved;"
                " come back tomorrow for more blueprints."
            )
            return
        blueprints = self.host.call(self.host.book.library.keep, puzzle)
        if blueprints is not None:
            text = solve_text(puzzle.tome, puzzle.moves, blueprints)
            self.result.setText(text)
            self.host.say(f"Solved! {text}")

    def _show_puzzle(self) -> None:
        puzzle = self.puzzle
        self.board.show_puzzle(puzzle)
        self.board.setVisible(puzzle is not None)
        if puzzle is None:
            self.heading.setText(f"{TOME_ICONS[self.tome]} Ready to read the {self.tome.label}")
            self.moves.setText("")
            self.action.setText("Start (Space)")
        else:
            self.heading.setText(
                f"{TOME_ICONS[puzzle.tome]} {puzzle.tome.label}:"
                f" {puzzle.in_place()} of {puzzle.size * puzzle.size - 1} blocks in place"
            )
            self.moves.setText(moves_text(puzzle.moves))
            self.action.setText("Give up" if self.solving else "Next puzzle (Space)")
        for button in self.tome_buttons.values():
            button.setDisabled(self.solving or button.property("locked") is True)

    # ----- the page -----

    def choose(self, tome: Tome) -> None:
        """Make ``tome`` the one puzzles come from (remembered on this device)."""
        if self.solving:
            return
        self.tome = tome
        self.host.call(self.host.book.set_setting, TOME_SETTING, tome.key)
        self.refresh()

    def opened(self) -> None:
        """Show the latest, now the page is in view (it takes the focus, for the arrow keys)."""
        self.refresh()
        self.setFocus()

    def refresh(self) -> None:
        """Show the latest Wits, solves and blueprints (a puzzle under way is left alone)."""
        state = self.host.call(self.host.book.library.state)
        if state is None:
            return
        unlocked = {t.tome for t in state.tomes if t.reason is None}
        if self.tome not in unlocked:
            self.tome = Tome.PRIMER
        for tome_state in state.tomes:
            button = self.tome_buttons[tome_state.tome]
            button.setProperty("locked", tome_state.reason is not None)
            button.setChecked(tome_state.tome is self.tome)
            tip = tome_text(tome_state.tome)
            button.setToolTip(f"{tip} {tome_state.reason}" if tome_state.reason else tip)
        self.blueprints.setText(blueprints_text(state.blueprints))
        self.wits_text.setText(
            f"Wits level {state.wits_level}  ·  {state.daily_solves} solves kept a day"
        )
        self.today_text.setText(self._today_text(state))
        self._show_puzzle()

    @staticmethod
    def _today_text(state: LibraryState) -> str:
        if state.practice:
            return (
                f"Today's {state.daily_solves} puzzles are solved: "
                "more are practice until tomorrow."
            )
        return f"Solves kept today: {state.solved_today} of {state.daily_solves}."
