"""A game's Prizes pop-up on the phone: open boxes, and wear or buy its cosmetics.

The same as the computer's window (:mod:`numbergoup.wording.prizes` says what's
in it): the boxes waiting and the shards, Open and what the last box held, the
odds, then each slot's cosmetics (a colour swatch and a name, until the art
comes) with Wear, Take off or Buy. What's worn shows from the next game.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

import flet as ft

from numbergoup.design import BODY_MEDIUM, SPACE_S
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.collection import Collection
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.wording.prizes import (
    BUY,
    TAKE_OFF,
    WEAR,
    Choice,
    choices,
    odds_text,
    opened_text,
    summary_text,
)

SWATCH = 18  # pixels


class PrizesPopup:
    """One game's prizes, in a pop-up; ``closed`` is called when it's closed."""

    def __init__(
        self, host: ScreenHost, cabinet: Cabinet, closed: Callable[[], None] | None = None
    ) -> None:
        """Build the pop-up for ``cabinet``'s prizes, as they are now."""
        self.host = host
        self.cabinet = cabinet
        self.closed = closed
        self.summary = ft.Text("", size=16, weight=ft.FontWeight.W_600)
        self.held = ft.Text("", size=14)
        self.open_button = ft.FilledButton("Open a box", on_click=lambda _e: self.open_box())
        self.rows = ft.Column(spacing=SPACE_S, scroll=ft.ScrollMode.AUTO, height=360)
        self.buttons: dict[str, ft.OutlinedButton] = {}  # by cosmetic key
        self.dialog = ft.AlertDialog(
            title=ft.Text(f"{cabinet.label} prizes"),
            content=ft.Column(
                [
                    self.summary,
                    self.open_button,
                    self.held,
                    ft.Text(odds_text(), size=12, color=host.colours.muted),
                    self.rows,
                    ft.Text(
                        "What you wear shows from your next game.",
                        size=12,
                        color=host.colours.muted,
                    ),
                ],
                tight=True,
                spacing=8,
            ),
            actions=[ft.TextButton("Done", on_click=lambda _e: self.close())],
        )
        self.refresh()

    def show(self) -> None:
        """Pop it up."""
        self.host.page.show_dialog(self.dialog)

    def close(self) -> None:
        """Close it."""
        self.host.page.pop_dialog()
        if self.closed is not None:
            self.closed()

    def refresh(self) -> None:
        """Show the boxes, shards and cosmetics as they are now."""
        found: list[Collection] = []
        if not self.host.attempt(lambda: found.append(self.host.companion.prizes())):
            return
        collection = found[0]
        self.summary.value = summary_text(collection, self.cabinet)
        self.open_button.disabled = collection.boxes_for(self.cabinet) == 0
        self.buttons = {}
        self.rows.controls = [
            control
            for slot, row_choices in choices(collection, self.cabinet)
            for control in (
                ft.Text(slot.label, weight=ft.FontWeight.W_600),
                *(self._row(choice) for choice in row_choices),
            )
        ]
        with contextlib.suppress(RuntimeError):  # not on the page yet
            self.dialog.update()

    def open_box(self) -> None:
        """Open a box, and say what it held."""
        opened: list[Any] = []
        if self.host.attempt(lambda: opened.append(self.host.companion.open_box(self.cabinet))):
            self.host.sounds.play("prize_box")
            self.held.value = opened_text(opened[0])
        self.refresh()

    def choose(self, choice: Choice) -> None:
        """Do what ``choice``'s button says: wear, take off or buy its cosmetic."""
        companion, cosmetic = self.host.companion, choice.cosmetic
        if choice.action == WEAR:
            self.host.attempt(lambda: companion.wear(cosmetic))
        elif choice.action == TAKE_OFF:
            self.host.attempt(lambda: companion.take_off(cosmetic.cabinet, cosmetic.slot))
        elif choice.action == BUY:
            self.host.attempt(lambda: companion.buy(cosmetic))
        self.refresh()

    def _row(self, choice: Choice) -> ft.Row:
        button = ft.OutlinedButton(
            choice.button,
            disabled=not choice.enabled,
            on_click=lambda _e, c=choice: self.choose(c),
        )
        self.buttons[choice.cosmetic.key] = button
        swatch = ft.Container(
            width=SWATCH, height=SWATCH, bgcolor=choice.cosmetic.colour, border_radius=4
        )
        return ft.Row(
            [swatch, ft.Text(choice.text, size=BODY_MEDIUM.size, expand=True), button],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
