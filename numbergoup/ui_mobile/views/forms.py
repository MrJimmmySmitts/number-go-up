"""Small pop-up forms the Calendar and Coffers tabs share: fields, Save, and perhaps Delete.

A :class:`Form` saves through the host's ``attempt``, so a refusal is said and
the form stays open with what was typed. It closes its own dialog rather than
the topmost one, which may be a toast. A :class:`DayButton` picks a day with
the phone's date picker; :func:`name_chips` offers names to fill a field with.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from typing import Any

import flet as ft

from numbergoup.design import SPACE_S
from numbergoup.domain.text import short_date
from numbergoup.ui_mobile.views.host import ScreenHost

NO_DAY = "No day"
PICK_YEARS = 10  # how far either side of today the date picker goes


def field(label: str, value: str = "", *, number: bool = False) -> ft.TextField:
    """Return a text field labelled ``label`` (with a number pad if ``number``)."""
    return ft.TextField(
        label=label,
        value=value,
        dense=True,
        capitalization=None if number else ft.TextCapitalization.SENTENCES,
        keyboard_type=ft.KeyboardType.NUMBER if number else ft.KeyboardType.TEXT,
    )


class Form:
    """A pop-up of ``fields`` with Save, Cancel and (when given) Delete."""

    def __init__(
        self,
        host: ScreenHost,
        title: str,
        fields: list[ft.Control],
        save: Callable[[], Any],
        *,
        done: Callable[[], None],
        delete: Callable[[], Any] | None = None,
        confirm: str = "",
    ) -> None:
        """Build the form; ``done`` runs once it saved or deleted.

        ``confirm``, if given, is asked before deleting (Delete, then Delete again).
        """
        self.host = host
        self._save = save
        self._delete = delete
        self._done = done
        self.confirm = confirm
        self.asking = False
        self.question = ft.Text(confirm, color=host.colours.red, visible=False)
        self.delete_button = ft.TextButton(
            "Delete", on_click=lambda _e: self.delete(), visible=delete is not None
        )
        self.save_button = ft.FilledButton("Save", on_click=lambda _e: self.save())
        self.dialog = ft.AlertDialog(
            title=ft.Text(title),
            content=ft.Column([*fields, self.question], tight=True, spacing=12),
            actions=[
                self.delete_button,
                ft.TextButton("Cancel", on_click=lambda _e: self.close()),
                self.save_button,
            ],
        )

    def show(self) -> None:
        """Pop it up."""
        self.host.page.show_dialog(self.dialog)

    def close(self) -> None:
        """Close this form (not whatever is on top of it)."""
        self.dialog.open = False
        self.host.page.update()

    def save(self) -> None:
        """Save; close if that worked, else say why and stay open."""
        if self.host.attempt(self._save):
            self.close()
            self._done()

    def delete(self) -> None:
        """Delete (asking first, if the form asks); close if that worked."""
        if self._delete is None:
            return
        if self.confirm and not self.asking:
            self.asking = True
            self.question.visible = True
            self.delete_button.content = "Delete it"
            self.host.page.update()
            return
        if self.host.attempt(self._delete):
            self.close()
            self._done()


class DayButton:
    """A button showing a day; tapping it opens the date picker. It can allow no day."""

    def __init__(
        self,
        host: ScreenHost,
        day: date | None,
        *,
        optional: bool = False,
        changed: Callable[[date | None], None] | None = None,
    ) -> None:
        """Start on ``day``; ``optional`` adds a **No day** button; ``changed`` hears each pick."""
        self.host = host
        self.day = day
        self.changed = changed
        self.button = ft.OutlinedButton("", icon=ft.Icons.EVENT, on_click=lambda _e: self.pick())
        self.clear_button = ft.TextButton(NO_DAY, on_click=lambda _e: self.set_day(None))
        self.clear_button.visible = optional
        self.control = ft.Row([self.button, self.clear_button], spacing=4)
        self._show()

    def _show(self) -> None:
        self.button.content = short_date(self.day) if self.day else NO_DAY
        self.clear_button.disabled = self.day is None

    def set_day(self, day: date | None) -> None:
        """Show ``day`` (``None``: no day)."""
        self.day = day
        if self.changed is not None:
            self.changed(day)
        self._show()
        self.host.page.update()

    def pick(self) -> None:
        """Open the date picker on the day shown (or today)."""
        start = self.day or self.host.companion.day_today()
        span = timedelta(days=365 * PICK_YEARS)
        picker = ft.DatePicker(
            value=start, first_date=start - span, last_date=start + span
        )  # fmt: skip
        picker.on_change = lambda _e: self.picked(picker.value)
        self.host.page.show_dialog(picker)

    def picked(self, value: date | datetime | None) -> None:
        """Show the day picked (the picker may give a date and time)."""
        if value is not None:
            self.set_day(value.date() if isinstance(value, datetime) else value)


def name_chips(names: Iterable[str], target: ft.TextField, page: ft.Page) -> ft.Control:
    """Return a row of ``names`` that fill ``target`` when tapped (for picking a category)."""

    def fill(name: str) -> None:
        target.value = name
        page.update()

    return ft.Row(
        [
            ft.OutlinedButton(name, on_click=lambda _e, n=name: fill(n), height=32)
            for name in names
        ],
        wrap=True,
        spacing=SPACE_S,
        run_spacing=SPACE_S,
    )
