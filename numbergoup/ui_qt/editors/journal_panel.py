"""The bullet journal panel (Qt): a day's bullets, the date and its tier."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from numbergoup.design import CORNER_M, SPACE_L, SPACE_M, SPACE_S, SPACE_XL, SPACE_XS
from numbergoup.domain.text import long_date, short_date
from numbergoup.palette import rarity_colour, tint
from numbergoup.ui_qt.editors.bullet_editor import BulletEditor, BulletRow
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.banner import with_banner
from numbergoup.ui_qt.widgets.date_picker import DatePicker
from numbergoup.ui_qt.widgets.pill import Pill
from numbergoup.ui_qt.widgets.tip import item
from numbergoup.wording.item_cards import ItemCard

if TYPE_CHECKING:
    from numbergoup.ui_qt.host import EditorHost

SAVE_DELAY_MS = 700
HINT = "Enter adds a bullet  ·  Click the date for the calendar  ·  Right-click for more"


class JournalEditor(BulletEditor):
    """The journal's bullets: each saved a moment after typing stops, as its own entry."""

    def __init__(self, panel: JournalPanel) -> None:
        """Edit the bullets of ``panel``'s day."""
        super().__init__(panel.host.colours)
        self._panel = panel

    def edited(self, row: BulletRow) -> None:
        """Save a moment after typing stops."""
        row.save_timer.start(SAVE_DELAY_MS)  # restarts on each key; firing commits the row

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Write a row to the database, removing it if it was left empty."""
        row.save_timer.stop()
        if row not in self.rows:
            return
        panel = self._panel
        host, book = panel.host, panel.host.book
        text = " ".join(row.value().split())
        if not text:
            if finishing:
                self.discard(row)
                self.remove(row)
                panel.update_count()
            return
        if row.entry_id is None:
            entry = host.call(book.journal.add, panel.day, text, self._previous_saved_id(row))
            if entry is not None:
                row.entry_id = entry.id
                row.saved_text = text
                panel.update_count()
        elif text != row.saved_text:
            updated = host.call(book.journal.update, row.entry_id, text)
            row.saved_text = row.saved_text if updated is None else text

    def discard(self, row: BulletRow) -> None:
        """Delete a removed bullet from the database."""
        if row.entry_id is not None:
            self._panel.host.call(self._panel.host.book.journal.delete, row.entry_id)
            row.entry_id = None
        self._panel.update_count()

    def flush(self) -> None:
        """Save every row now, dropping empty ones."""
        for row in list(self.rows):
            self.commit(row, finishing=True)

    def row_menu(self, position: QPoint, row: BulletRow) -> None:
        """Offer turning a bullet into a task, moving it, or deleting it."""
        self.commit(row)
        self._panel.row_menu(position, row)

    def _previous_saved_id(self, row: BulletRow) -> int | None:
        for earlier in reversed(self.rows[: self.rows.index(row)]):
            if earlier.entry_id is not None:
                return earlier.entry_id
        return None


class JournalPanel(QFrame):
    """The journal: a date's bullets, saved as you type, scored as an automatic task."""

    def __init__(self, host: EditorHost, day: date, parent: QWidget | None = None) -> None:
        """Build the panel showing ``day``."""
        super().__init__(parent)
        self.host = host
        self.book = host.book
        self.day = day
        self._narrow = False
        palette = host.colours
        self.setObjectName("card")
        box = QVBoxLayout()
        box.setContentsMargins(SPACE_XL, SPACE_L, SPACE_XL, SPACE_L)
        box.setSpacing(SPACE_M)

        top = with_banner(self, box)
        top.setSpacing(SPACE_S)
        heading = self._heading = QLabel("Bullet journal")
        heading.setObjectName("heading")
        top.addWidget(heading)
        self._count = QLabel("")
        self._count.setObjectName("small")
        top.addWidget(self._count)
        top.addStretch(1)
        self._next_tier = QLabel("")
        self._next_tier.setObjectName("small")
        top.addWidget(self._next_tier)
        self.tier_pill = Pill("", palette.muted, palette.track)
        top.addWidget(self.tier_pill)

        nav = QFrame()
        nav.setObjectName("nav")
        nav.setStyleSheet(
            f"QFrame#nav {{ background: {palette.field}; border: 1px solid {palette.border};"
            f" border-radius: {CORNER_M}px; }}"
        )
        row = QHBoxLayout(nav)
        row.setContentsMargins(SPACE_XS, SPACE_XS, SPACE_XS, SPACE_XS)
        earlier = self._button("‹", lambda: self.go(-1), "arrow")
        earlier.setToolTip("The day before")
        row.addWidget(earlier)
        row.addStretch(1)
        self._date = self._button("", self._pick_day, "date")
        self._date.setToolTip("Pick a day on the calendar; shaded days have entries")
        row.addWidget(self._date)
        row.addStretch(1)
        self._today = self._button("Today", self.go_today, "secondary")
        self._today.setToolTip("Back to today's page")
        set_kind(self._today, size="small")
        row.addWidget(self._today)
        later = self._button("›", lambda: self.go(1), "arrow")
        later.setToolTip("The day after")
        row.addWidget(later)
        box.addWidget(nav)

        self.editor = JournalEditor(self)
        box.addWidget(self.editor, 1)
        self._hint = QLabel(HINT)
        self._hint.setObjectName("small")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        box.addWidget(self._hint)
        self.show_entries()

    def _button(self, text: str, command: object, kind: str) -> QPushButton:
        button = QPushButton(text)
        set_kind(button, kind=kind)
        button.clicked.connect(lambda _checked=False: command())  # type: ignore[operator]
        return button

    def fit_to(self, *, short: bool, narrow: bool) -> None:
        """Show the compact form when the panel is one row tall or one column wide."""
        self._hint.setVisible(not short and not narrow)
        self._count.setVisible(not narrow)
        self._next_tier.setVisible(not narrow)
        self._narrow = narrow  # the date and title are shorter, so they fit
        self._heading.setText("Journal" if narrow else "Bullet journal")
        self._date.setText(self._date_text())

    # ----- showing a day -----

    def show_entries(self) -> None:
        """Show the current day's bullets."""
        entries = self.book.journal.entries_on(self.day)
        self.editor.fill(
            ((entry.id, entry.text) for entry in entries),
            "Add a bullet…" if entries else "Start writing…",
        )
        self._date.setText(self._date_text())
        on_today = self.day == self.book.today()
        self._today.setEnabled(not on_today)
        self.update_count()

    def _date_text(self) -> str:
        return short_date(self.day) if self._narrow else long_date(self.day)

    def update_count(self) -> None:
        """Refresh the bullet count and the day's tier."""
        palette = self.host.colours
        saved = sum(1 for row in self.editor.rows if row.entry_id is not None)
        self._count.setText(f"{saved} bullet{'' if saved == 1 else 's'}")
        state = self.book.journal.state(self.day)
        if state.tier is None:
            self.tier_pill.recolour(palette.muted, palette.track, "Write to log the journal")
        else:
            colour = rarity_colour(state.tier, palette)
            self.tier_pill.recolour(
                colour,
                tint(colour, palette),
                f"◆ {state.tier.label.upper()}  ·  WIS +{state.reward}",
            )
        upcoming = state.next_tier
        self.tier_pill.setToolTip(
            item(
                palette,
                ItemCard(
                    f"{state.tier.label} journal" if state.tier else "Today's journal",
                    state.tier,
                    "Journal tier",
                    ("The more you write, the rarer the day's tier",),
                    (f"+{state.reward} WIS",) if state.tier else (),
                    "" if state.tier else "Write a bullet to start.",
                    "Ink remembers what the mind forgets.",
                ),
            )
        )
        if upcoming is None:
            self._next_tier.setText("Top tier!")
            self._next_tier.setToolTip("")
            self._next_tier.setStyleSheet("")
        else:
            needed, rarity = upcoming
            self._next_tier.setText(f"{needed - state.bullets} more for {rarity.label}")
            self._next_tier.setToolTip(
                item(
                    palette,
                    ItemCard(
                        f"{rarity.label} at {needed} bullets",
                        rarity,
                        "Next journal tier",
                        hint=f"Write {needed - state.bullets} more today to reach it.",
                    ),
                )
            )
            self._next_tier.setStyleSheet(f"color: {rarity_colour(rarity, palette)};")

    def show_day(self, day: date) -> None:
        """Save any edits, then switch to ``day``."""
        self.editor.flush()
        self.day = day
        self.show_entries()

    def go(self, days: int) -> None:
        """Move forward or back by ``days``."""
        self.show_day(self.day + timedelta(days=days))

    def go_today(self) -> None:
        """Show today."""
        self.show_day(self.book.today())

    def flush(self) -> None:
        """Save every bullet now."""
        self.editor.flush()

    # ----- calendar -----

    def ask_date(self, anchor: QWidget, selected: date | None, title: str) -> date | None:
        """Ask for a day on a calendar under ``anchor`` (days with entries are shaded)."""
        palette = self.host.colours
        highlights = {
            day: rarity_colour(tier, palette) for day, tier in self.book.journal.tiers().items()
        }
        picker = DatePicker(
            self.host.dialog_parent(), palette, selected=selected, today=self.book.today(),
            title=title, highlights=highlights,
        )  # fmt: skip
        return picker.ask(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _pick_day(self) -> None:
        day = self.ask_date(self._date, self.day, "SHADED DAYS HAVE ENTRIES")
        if day is not None:
            self.show_day(day)

    # ----- the bullet menu -----

    def row_menu(self, position: QPoint, row: BulletRow) -> None:
        """Offer turning a bullet into a task, moving it, or deleting it."""
        menu = QMenu(self)
        if row.entry_id is not None:
            entry_id = row.entry_id
            self._action(menu, "Add to the task catalogue", lambda: self.copy_to_tasks(entry_id))
            self._action(menu, "Move to another day…", lambda: self._move(row))
            menu.addSeparator()
        self._action(menu, "Delete bullet", lambda: self.delete(row))
        menu.exec(position)

    @staticmethod
    def _action(menu: QMenu, label: str, command: object) -> None:
        action = QAction(label, menu)
        action.triggered.connect(lambda _checked=False: command())  # type: ignore[operator]
        menu.addAction(action)

    def copy_to_tasks(self, entry_id: int) -> None:
        """Add a bullet to the catalogue as a task."""
        task = self.host.call(self.book.tasks.copy_from_journal, entry_id)
        if task is not None:
            self.host.say(f"Added “{task.title}” to {task.category.label} and Daily tasks.")

    def _move(self, row: BulletRow) -> None:
        day = self.ask_date(row, None, "MOVE TO")
        if day is not None:
            self.move_to(row, day)

    def move_to(self, row: BulletRow, day: date) -> None:
        """File a bullet under another day."""
        if row.entry_id is None:
            return
        if self.host.call(self.book.journal.move, row.entry_id, day) is not None:
            self.editor.remove(row)
            self.update_count()
            self.host.say(f"Moved to {long_date(day)}.")

    def delete(self, row: BulletRow) -> None:
        """Delete a bullet."""
        self.editor.discard(row)
        self.editor.remove(row)
        self.update_count()
