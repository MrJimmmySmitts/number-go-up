"""The Quest Board panel (Qt): the quests under way, and ways to start or import one.

Each quest is a row with a bar of steps done and what's next; clicking it opens
its page in the panels' place, or, given a
:class:`~numbergoup.ui_qt.quest_board.checklist.QuestChecklist` (the mini window's),
its checklist in the list's place. **+ Quest** starts one by hand; **Forge** makes
one from a goal and five answers; **Tome** adds a ready-made one from the Quest Tome;
**Import** adds one from a quest file (``.quest.md``) or an HTML guide. Narrow,
Forge, Tome and Import go into a **More** menu, so no button's words are cut. One
cell small, the panel shows only the first few quests.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from numbergoup.design import SPACE_M, SPACE_S, SPACE_XL
from numbergoup.ui_qt.quest_board.dialogs import QuestDialog
from numbergoup.ui_qt.quest_board.files import import_quest
from numbergoup.ui_qt.quest_board.forge import ForgeDialog
from numbergoup.ui_qt.quest_board.quest_row import QuestRow
from numbergoup.ui_qt.quest_board.tome import TomeDialog
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.transitions import changing
from numbergoup.ui_qt.widgets.banner import with_banner
from numbergoup.ui_qt.widgets.row_list import RowList, faint
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import FORGE, NO_QUESTS, SUBTITLE, TITLE, TOME, trophies_text

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import QuestBoardHost
    from numbergoup.ui_qt.quest_board.checklist import QuestChecklist

SMALL_QUESTS = 2
"""How many quests a small panel shows."""


class QuestBoardPanel(QFrame):
    """The Quest Board in the Town Square: a row for each quest, with + Quest and Import."""

    def __init__(
        self,
        host: QuestBoardHost,
        parent: QWidget | None = None,
        *,
        checklist: QuestChecklist | None = None,
    ) -> None:
        """Build the panel; given a ``checklist``, a quest opens in it instead of its page."""
        super().__init__(parent)
        self.host = host
        self.compact = False
        self.narrow = False
        self.checklist = checklist
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
        box.setSpacing(8)

        self._body = box
        top = with_banner(self, box)
        self._top = top
        top.setSpacing(SPACE_S)
        self.heading = QLabel(TITLE)
        self.heading.setObjectName("heading")
        self.subtitle = QLabel(SUBTITLE)
        self.subtitle.setObjectName("small")
        top.addWidget(self.heading)
        top.addWidget(self.subtitle)
        top.addStretch(1)
        self.new_button = self._button("+ Quest", self.new_quest, "primary")
        self.forge_button = self._button("⚒ Forge", self.open_forge, "secondary")
        self.tome_button = self._button("📜 Tome", self.open_tome, "secondary")
        self.import_button = self._button("Import", self.import_file, "secondary")
        self.more_button = self._button("More ▾", self._show_more, "secondary")
        self.more_button.setToolTip(card(
            host.colours, "More ways to start", details=(f"{FORGE}, {TOME} and Import",)
        ))  # fmt: skip
        self.more_button.hide()
        for button, (title, line, flavour) in (
            (self.new_button, ("New quest", "Start one by hand, step by step", "")),
            (self.forge_button, (
                FORGE, "Five questions make a plan for any goal", "Strike while it's hot."
            )),
            (self.tome_button, (TOME, "Add a ready-made quest", "Dog-eared, but wise.")),
            (self.import_button, (
                "Import", "From a quest file (.quest.md) or an HTML guide", ""
            )),
        ):  # fmt: skip
            button.setToolTip(card(host.colours, title, details=(line,), flavour=flavour))
            top.addWidget(button)
        top.addWidget(self.more_button)
        if checklist is not None:  # its way back and to the full page, in the banner
            top.insertWidget(0, checklist.back)
            top.addWidget(checklist.full)

        self.list = RowList()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.list)
        if checklist is not None:
            self.stack.addWidget(checklist)
            checklist.closed.connect(self.show_list)
        box.addWidget(self.stack, 1)
        self._show_buttons()
        self.refresh()

    @staticmethod
    def _button(text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind, size="small")
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show only the first quests when the panel is small, and fewer words when narrow."""
        self.compact = short and narrow
        self.narrow = narrow
        side = SPACE_M if narrow else SPACE_XL  # narrow, the room goes to the words
        for layout in (self._top, self._body):
            margins = layout.contentsMargins()
            layout.setContentsMargins(side, margins.top(), side, margins.bottom())
        self.heading.setVisible(not narrow)
        self.subtitle.setVisible(not (short or narrow))
        self._show_buttons()
        self.refresh()

    def _show_buttons(self) -> None:
        """Show the buttons that fit: the checklist's over it, a **More** menu when narrow."""
        listing = not self.checklist_open
        if self.checklist is not None:
            self.checklist.back.setVisible(not listing)
            self.checklist.full.setVisible(not listing)
        self.new_button.setVisible(listing)
        self.more_button.setVisible(listing and self.narrow)
        for button in (self.forge_button, self.tome_button, self.import_button):
            button.setVisible(listing and not self.narrow)

    def more_menu(self) -> QMenu:
        """Return the **More** menu: the Quest Forge, the Quest Tome and Import."""
        menu = QMenu(self)
        for label, command in (
            (f"⚒ {FORGE}…", self.open_forge),
            (f"📜 {TOME}…", self.open_tome),
            ("Import…", self.import_file),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        return menu

    def _show_more(self) -> None:
        menu = self.more_menu()
        menu.exec(self.more_button.mapToGlobal(self.more_button.rect().bottomLeft()))
        menu.deleteLater()

    # ----- the checklist -----

    @property
    def checklist_open(self) -> bool:
        """Whether a quest's checklist is showing in the list's place."""
        return self.checklist is not None and self.stack.currentWidget() is self.checklist

    def open_quest(self, quest_id: int) -> None:
        """Open the quest ``quest_id``: in the checklist if there is one, else its page."""
        checklist = self.checklist
        if checklist is None:
            self.host.open_quest(quest_id)
            return
        with changing(self.stack, 1):
            self.stack.setCurrentWidget(checklist)
            self._show_buttons()
            checklist.show_quest(quest_id)

    def show_list(self) -> None:
        """Go back from a quest's checklist to the list of quests."""
        if not self.checklist_open:
            return
        with changing(self.stack, -1):
            self.stack.setCurrentWidget(self.list)
            self._show_buttons()
        self.refresh()

    # ----- going places -----

    def new_quest(self) -> None:
        """Ask for a new quest's title, start it and open it."""
        dialog = QuestDialog(self.host)
        if dialog.exec() and dialog.made is not None:
            self.open_quest(dialog.made)

    def open_forge(self) -> None:
        """Open the Quest Forge; open the quest forged in it."""
        dialog = ForgeDialog(self.host)
        if dialog.exec() and dialog.made is not None:
            self.open_quest(dialog.made)

    def open_tome(self) -> None:
        """Open the Quest Tome; open the quest added from it."""
        dialog = TomeDialog(self.host)
        if dialog.exec() and dialog.added is not None:
            self.open_quest(dialog.added)

    def import_file(self) -> None:
        """Ask for a quest file, add its quest and open it."""
        state = import_quest(self.host)
        if state is not None:
            self.open_quest(state.quest.id)

    # ----- drawing -----

    def rows(self) -> list[QuestRow]:
        """Return the quests' rows shown (for tests)."""
        return [row for row in self.list.rows() if isinstance(row, QuestRow)]

    def refresh(self) -> None:
        """Redraw the quests from the profile, and the open checklist."""
        if self.checklist_open and self.checklist is not None:
            self.checklist.refresh()
        board = self.host.book.quest_board.board()
        self.subtitle.setText(trophies_text(board))
        if self.compact:
            board = board[:SMALL_QUESTS]
        main = self.host.book.quest_board.main()
        rows: list[QWidget] = [
            QuestRow(
                state,
                self.open_quest,
                self.host.colours,
                main=main is not None and main.quest.id == state.quest.id,
            )
            for state in board
        ]
        self.list.show_rows(rows or [faint(NO_QUESTS)])
