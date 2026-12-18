"""The month's entries (Qt), newest first, each changed or deleted from its right-click menu."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QInputDialog, QMenu, QVBoxLayout, QWidget

from numbergoup.domain.budget import Entry, MonthBudget
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.budget.rows import EntryRow
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.row_list import RowList, faint
from numbergoup.wording.budget import NO_ENTRIES

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import BudgetHost


class EntriesView(QWidget):
    """The month's entries, with a menu on each to change or delete it."""

    def __init__(self, host: BudgetHost, parent: QWidget | None = None) -> None:
        """Build the view; :meth:`show_month` fills it."""
        super().__init__(parent)
        self.host = host
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.list = RowList()
        box.addWidget(self.list)

    def show_month(self, month: MonthBudget) -> None:
        """List ``month``'s entries, newest first."""
        rows = [EntryRow(entry, self.host.colours, self.entry_menu) for entry in month.entries]
        self.list.show_rows(list(rows) or [faint(NO_ENTRIES)])

    def entry_rows(self) -> list[EntryRow]:
        """Return the entries' rows, in order (for tests and tools)."""
        return [row for row in self.list.rows() if isinstance(row, EntryRow)]

    def entry_menu(self, point: QPoint, entry: Entry) -> None:
        """Offer changing ``entry``'s amount, note, day or category, or deleting it."""
        menu = QMenu(self)
        for label, command in (
            ("Change the amount…", lambda: self.ask_amount(entry)),
            ("Change the note…", lambda: self.ask_note(entry)),
            ("Move to another day…", lambda: self.ask_day(entry)),
            ("Move to another category…", lambda: self.ask_category(entry)),
            ("Delete", lambda: self.delete(entry)),
        ):
            action = QAction(label, menu)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        menu.exec(point)

    def change(
        self,
        entry: Entry,
        *,
        day: date | None = None,
        category: str | None = None,
        amount: str | None = None,
        note: str | None = None,
    ) -> None:
        """Save ``entry`` with whichever of its parts are given changed (the service checks)."""
        self.host.call(
            lambda: self.host.book.budget.change_entry(
                entry.id,
                day=entry.day if day is None else day,
                category=entry.category if category is None else category,
                amount=format_amount(entry.amount) if amount is None else amount,
                note=entry.note if note is None else note,
            )
        )

    def ask_amount(self, entry: Entry) -> None:
        """Ask for a new amount."""
        amount, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Change the amount", "Amount:",
            text=format_amount(entry.amount),
        )  # fmt: skip
        if ok:
            self.change(entry, amount=amount)

    def ask_note(self, entry: Entry) -> None:
        """Ask for a new note."""
        note, ok = QInputDialog.getText(
            self.host.dialog_parent(), "Change the note", "Note:", text=entry.note
        )
        if ok:
            self.change(entry, note=note)

    def ask_day(self, entry: Entry) -> None:
        """Ask for another day on a calendar."""
        picker = DatePicker(
            self.host.dialog_parent(), self.host.colours, selected=entry.day,
            today=self.host.book.today(), title="MOVE TO",
        )  # fmt: skip
        day = picker.ask(self.mapToGlobal(QPoint(0, 0)))
        if day is not None and day != entry.day:
            self.change(entry, day=day)

    def ask_category(self, entry: Entry) -> None:
        """Ask for another of the plan's categories."""
        names = [c.name for c in self.host.book.budget.categories()]
        if not names:
            return
        current = names.index(entry.category) if entry.category in names else 0
        name, ok = QInputDialog.getItem(
            self.host.dialog_parent(), "Move to another category", "Category:", names, current,
            editable=False,
        )  # fmt: skip
        if ok:
            self.change(entry, category=name)

    def delete(self, entry: Entry) -> None:
        """Take ``entry`` out."""
        if self.host.call(self.host.book.budget.delete_entry, entry.id) is not None:
            self.host.say(f"Deleted {format_amount(entry.amount)} of {entry.category}.")
