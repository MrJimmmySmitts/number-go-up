"""A phone game's controls under the play area: the arrows, the slide strip and buttons.

:class:`GameControls` is the part of the game screen that makes them, kept
under the play area so a finger doesn't cover the game: arrow buttons (Snake),
a strip to slide along (Brick Breaker's paddle), or buttons (Pinball's). A held
control stays pressed while a finger is on it, even sliding.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import flet as ft
import flet.canvas as cv
from arcadekit.core import Control

from numbergoup.ui_mobile.views.game_parts.state import GameState

if TYPE_CHECKING:
    from numbergoup.ui_mobile.arcade.shelf import TouchButton

STRIP = 64  # the slide strip's height, in pixels
ARROWS = (
    (Control.UP, ft.Icons.ARROW_UPWARD),
    (Control.LEFT, ft.Icons.ARROW_BACK),
    (Control.DOWN, ft.Icons.ARROW_DOWNWARD),
    (Control.RIGHT, ft.Icons.ARROW_FORWARD),
)


class GameControls(GameState):
    """A game screen's controls under the play area (a part of it)."""

    if TYPE_CHECKING:  # what it uses from the screen's other parts

        def new_game(self, variant: str | None = None) -> None:
            """Start again (the screen itself)."""

    # ----- the slide strip -----

    def _strip(self) -> ft.GestureDetector:
        """Return the strip under the play area that a finger slides along to steer."""
        colours = self.host.colours
        sized = cv.Canvas(left=0, top=0, right=0, bottom=0, on_resize=self._strip_sized)
        words = ft.Container(
            ft.Text("Slide here", size=12, color=colours.muted),
            alignment=ft.Alignment.CENTER,
            left=0,
            top=0,
            right=0,
            bottom=0,
        )
        face = ft.Container(
            ft.Stack([sized, words]),
            height=STRIP,
            bgcolor=colours.raised,
            border=ft.Border.all(1, colours.border),
            border_radius=12,
        )
        return ft.GestureDetector(
            content=face,
            on_pan_down=lambda event: self._slid(event.local_position),
            on_pan_update=lambda event: self._slid(event.local_position),
            on_tap_up=self._strip_tapped,
        )

    def _strip_sized(self, event: cv.CanvasResizeEvent) -> None:
        self.strip_width = float(event.width)

    def _along(self, position: Any) -> float | None:
        if position is None or self.strip_width <= 0:
            return None
        return float(position.x) / self.strip_width

    def _slid(self, position: Any) -> None:
        fraction = self._along(position)
        if fraction is not None:
            self.play.slide(fraction)

    def _strip_tapped(self, event: ft.TapEvent[Any]) -> None:
        if self.play.restarting:
            self.new_game()
        fraction = self._along(event.local_position)
        if fraction is not None:
            self.play.slide_tap(fraction)

    # ----- the arrows and buttons -----

    def _pad(self) -> ft.Column:
        """Return the four arrows under the play area, each pressed while a finger is on it."""
        colours = self.host.colours
        keys = {}
        for control, icon in ARROWS:
            face = ft.Container(
                ft.Icon(icon, color=colours.on_primary),
                width=72,
                height=52,
                border_radius=14,
                alignment=ft.Alignment.CENTER,
            )
            keys[control] = self._holder(face, control)
            face.bgcolor = colours.primary
        middle = ft.MainAxisAlignment.CENTER
        return ft.Column(
            [
                ft.Row([keys[Control.UP]], alignment=middle),
                ft.Row(
                    [keys[Control.LEFT], keys[Control.DOWN], keys[Control.RIGHT]],
                    alignment=middle,
                    spacing=10,
                ),
            ],
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _holder(
        self, content: ft.Container, control: Control, *, expand: bool = False
    ) -> ft.GestureDetector:
        """Return ``content`` made to hold ``control`` while a finger is on it (even sliding)."""
        content.bgcolor = ft.Colors.TRANSPARENT  # (an empty box would let touches through)
        content.expand = expand
        return ft.GestureDetector(
            content=content,
            expand=expand,
            on_pan_down=lambda _e: self.play.press(control),
            on_pan_end=lambda _e: self.play.release(control),
            on_pan_cancel=lambda _e: self.play.release(control),
        )

    def _button(self, button: TouchButton) -> ft.Control:
        colours = self.host.colours
        if not button.hold:
            return ft.FilledTonalButton(
                button.label, on_click=lambda _e: self.play.tap_control(button.control)
            )
        face = ft.Container(
            ft.Text(button.label, color=colours.on_primary, weight=ft.FontWeight.W_600),
            padding=ft.Padding.symmetric(horizontal=28, vertical=12),
            border_radius=20,
        )
        held = self._holder(face, button.control)
        face.bgcolor = colours.primary  # (a held button shows; the halves stay clear)
        return held
