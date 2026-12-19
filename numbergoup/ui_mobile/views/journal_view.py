"""The Journal screen (Write tab): any day's bullets, to add to, change, move or delete.

As the desktop's journal panel: the day at the top with the way back and on (and back to
today), the day's tier and what the next one needs, then its bullets. A tap on a bullet
changes it; its menu moves it to another day, makes it a task or deletes it (moving or
deleting takes the bullets under it too). Bullets sit at the levels written on the
desktop, and keep them when changed here. The box at the foot adds a top bullet to the
day shown, celebrated as on the Town Square.
"""

from __future__ import annotations

from datetime import date, timedelta

import flet as ft

from numbergoup.design import (
    BODY_MEDIUM,
    CORNER_FULL,
    LABEL_SMALL,
    SPACE_L,
    SPACE_M,
    SPACE_S,
    SPACE_XS,
)
from numbergoup.domain.journal import JournalEntry, JournalState
from numbergoup.domain.outline import BULLET_DOTS
from numbergoup.domain.progress import Outcome
from numbergoup.domain.tasks import Task
from numbergoup.domain.text import long_date
from numbergoup.palette import rarity_colour, tint
from numbergoup.pocket.words import ADD_JOURNAL
from numbergoup.ui_mobile.views.forms import DayButton, Form, field
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.moments import announce
from numbergoup.ui_mobile.views.row_motion import Fresh
from numbergoup.ui_mobile.views.steady_rows import SteadyRows

NO_BULLETS = "Nothing written on this day."
NO_TIER = "Write to log the journal"
TOP_TIER = "Top tier!"
TIER_TIP = (
    "The more you write, the rarer the day's tier, and the more WIS it earns. "
    "Ink remembers what the mind forgets."
)


def tier_text(state: JournalState) -> str:
    """Return the day's tier and its reward, or what starts one."""
    if state.tier is None:
        return NO_TIER
    return f"◆ {state.tier.label.upper()}  ·  WIS +{state.reward}"


def next_text(state: JournalState) -> str:
    """Return what the next tier needs."""
    if state.next_tier is None:
        return TOP_TIER
    needed, rarity = state.next_tier
    return f"{needed - state.bullets} more for {rarity.label}"


class JournalScreen:
    """The Journal; :meth:`refresh` redraws the day shown from the open profile."""

    def __init__(self, host: ScreenHost) -> None:
        """Build the (empty) screen, on today."""
        self.host = host
        self.day: date | None = None  # (today, until another day is chosen)
        self.control = ft.ListView(expand=True, spacing=SPACE_S, padding=SPACE_L)
        self.rows = SteadyRows(self.control)
        self.fresh = Fresh(host)  # (a bullet added or changed arrives lit; one deleted leaves)
        self.add_field = ft.TextField(
            hint_text=ADD_JOURNAL, dense=True, prefix_icon=ft.Icons.ADD,
            capitalization=ft.TextCapitalization.SENTENCES, on_submit=self._add,
        )  # fmt: skip

    @property
    def shown(self) -> date:
        """The day shown."""
        return self.day or self.host.companion.day_today()

    def refresh(self) -> None:
        """Redraw the day shown."""
        journal = self.host.companion.journal_day(self.shown)
        controls: list[ft.Control] = [self._top(), self._tier(journal.state)]
        if journal.entries:
            controls += [self._bullet(entry) for entry in journal.entries]
        else:
            controls.append(ft.Text(NO_BULLETS, color=self.host.colours.muted))
        controls.append(self.add_field)
        self.rows.show(controls)
        self.host.page.update()

    def show_day(self, day: date) -> None:
        """Show ``day`` (never after today)."""
        today = self.host.companion.day_today()
        self.day = None if day >= today else day
        self.refresh()

    def go(self, days: int) -> None:
        """Show the day ``days`` after the one shown (before, if negative)."""
        self.show_day(self.shown + timedelta(days=days))

    def _top(self) -> ft.Control:
        today = self.host.companion.day_today()

        def picked(day: date | None) -> None:
            if day is not None:
                self.show_day(day)

        picker = DayButton(self.host, self.shown, changed=picked)
        picker.button.content = long_date(self.shown)
        return ft.Row(
            [
                ft.IconButton(
                    ft.Icons.CHEVRON_LEFT,
                    tooltip="The day before",
                    on_click=lambda _e: self.go(-1),
                ),
                ft.Container(picker.button, expand=True, alignment=ft.Alignment.CENTER),
                ft.IconButton(
                    ft.Icons.CHEVRON_RIGHT,
                    tooltip="The day after",
                    on_click=lambda _e: self.go(1),
                    disabled=self.shown >= today,
                ),
                ft.TextButton(
                    "Today",
                    tooltip="Back to today",
                    on_click=lambda _e: self.show_day(today),
                    visible=self.shown < today,
                ),
            ],
            spacing=SPACE_XS,
        )

    def _tier(self, state: JournalState) -> ft.Control:
        colours = self.host.colours
        colour = rarity_colour(state.tier, colours) if state.tier else colours.muted
        pill = ft.Container(
            ft.Text(
                tier_text(state), size=LABEL_SMALL.size, weight=ft.FontWeight.W_700, color=colour
            ),
            bgcolor=tint(colour, colours) if state.tier else colours.track,
            border_radius=CORNER_FULL,
            padding=ft.Padding.symmetric(horizontal=SPACE_M, vertical=SPACE_XS),
            tooltip=TIER_TIP,
        )
        upcoming = state.next_tier
        hint_colour = rarity_colour(upcoming[1], colours) if upcoming else colours.muted
        count = f"{state.bullets} bullet{'' if state.bullets == 1 else 's'}"
        return ft.Row(
            [
                pill,
                ft.Text(next_text(state), size=BODY_MEDIUM.size, color=hint_colour, expand=True),
                ft.Text(count, size=BODY_MEDIUM.size, color=colours.muted),
            ],
            spacing=SPACE_S,
        )

    def _bullet(self, entry: JournalEntry) -> ft.Control:
        menu = ft.PopupMenuButton(
            items=[
                ft.PopupMenuItem(
                    "Change", icon=ft.Icons.EDIT, on_click=lambda _e: self._change(entry)
                ),
                ft.PopupMenuItem(
                    "Move to another day…",
                    icon=ft.Icons.EVENT,
                    on_click=lambda _e: self._move(entry),
                ),
                ft.PopupMenuItem(
                    "Add to the task catalogue",
                    icon=ft.Icons.ADD_TASK,
                    on_click=lambda _e: self._to_task(entry),
                ),
                ft.PopupMenuItem(
                    "Delete", icon=ft.Icons.DELETE_OUTLINE, on_click=lambda _e: self._delete(entry)
                ),
            ],
            tooltip="More",
        )
        return self.fresh.row(
            entry.id,
            ft.ListTile(
                leading=ft.Text(BULLET_DOTS[entry.level], size=BODY_MEDIUM.size),
                title=ft.Text(entry.text, size=BODY_MEDIUM.size),
                trailing=menu,
                dense=True,
                content_padding=ft.Padding.only(left=SPACE_XS + SPACE_L * entry.level),
                on_click=lambda _e: self._change(entry),
            ),
        )

    # ----- actions -----

    def _add(self, _event: object = None) -> None:
        text = self.add_field.value
        earned: list[tuple[int, Outcome | None]] = []
        companion = self.host.companion
        if self.host.attempt(lambda: earned.append(companion.add_bullet(self.shown, text))):
            self.add_field.value = ""
            entry_id, outcome = earned[0]
            self.fresh.mark(entry_id)
            if outcome is not None:
                announce(self.host, outcome, "Written in the journal.")
            self.refresh()

    def _change(self, entry: JournalEntry) -> None:
        text = field("Bullet", entry.text)
        deleted: list[bool] = []

        def done() -> None:
            if deleted:
                self.fresh.leave(entry.id, self.refresh)
            else:
                self.fresh.mark(entry.id)
                self.refresh()

        def delete() -> None:
            self.host.companion.delete_bullet(entry.id)
            deleted.append(True)

        Form(
            self.host,
            "Change the bullet",
            [text],
            lambda: self.host.companion.change_bullet(entry.id, text.value or ""),
            done=done,
            delete=delete,
        ).show()

    def _move(self, entry: JournalEntry) -> None:
        def moved(day: date | None) -> None:
            if day is not None and self.host.attempt(
                lambda: self.host.companion.move_bullet(entry.id, day)
            ):
                self.host.toast(f"Moved to {long_date(day)}.")  # (where it went: it leaves)
                self.fresh.leave(entry.id, self.refresh)

        DayButton(self.host, entry.day, changed=moved).pick()

    def _to_task(self, entry: JournalEntry) -> None:
        made: list[Task] = []
        if self.host.attempt(lambda: made.append(self.host.companion.bullet_to_task(entry.id))):
            task = made[0]
            self.host.toast(f"Added “{task.title}” to {task.category.label} and Daily tasks.")

    def _delete(self, entry: JournalEntry) -> None:
        if self.host.attempt(lambda: self.host.companion.delete_bullet(entry.id)):
            self.fresh.leave(entry.id, self.refresh)
