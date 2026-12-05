"""What a phone game screen holds: its game, play area, figures and buttons.

:class:`GameState` declares the screen's parts for the others to build on;
:class:`~numbergoup.ui_mobile.views.game_view.GameScreen` makes them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import flet as ft

    from numbergoup.ui_mobile.arcade.board import Board
    from numbergoup.ui_mobile.arcade.play import PhonePlay
    from numbergoup.ui_mobile.arcade.shelf import PhoneSpec
    from numbergoup.ui_mobile.views.host import ScreenHost


class GameState:
    """A game screen's parts: what its other parts build on."""

    host: ScreenHost
    spec: PhoneSpec[Any]
    play: PhonePlay
    board: Board
    best: int
    fastest: float | None  # the best time, for a game against the clock
    score: ft.Text
    record: ft.Text
    time: ft.Text
    fps: ft.Text
    pause_button: ft.OutlinedButton
    variants: ft.SegmentedButton | None  # only a game with variants has them
    prizes_button: ft.TextButton | None  # only a game with prizes has it
    strip_width: float
    _pinch: float  # the pinch's scale so far
    _running: bool
    _boxes: int  # the prize boxes the game has earned and were noted
