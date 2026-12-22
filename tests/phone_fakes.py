"""Stand-ins the phone screens' tests share: a host with no page, and reading text off controls.

Not a test module itself (no ``test_`` prefix); the phone tests import it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest import mock

import flet as ft

from numbergoup.domain.errors import UserError
from numbergoup.games.cabinets import Cabinet
from numbergoup.motion import Motion
from numbergoup.palette import DEFAULT_THEME
from numbergoup.pictures import COIN as COIN_PICTURE
from numbergoup.ui_mobile.companion import Companion
from numbergoup.wording.coin import COIN


class FakeHost:
    """What the screens need from :class:`~numbergoup.ui_mobile.views.app.PhoneApp`.

    The page and the sounds are mocks; toasts and the screens asked for are recorded.
    Background work runs at once, on the caller's thread.
    """

    colours = DEFAULT_THEME
    motion = Motion.FULL

    def __init__(self, companion: Companion) -> None:
        self.companion = companion
        self.page = mock.MagicMock()
        self.sounds = mock.MagicMock()
        self.toasts: list[str] = []
        self.shown: list[tuple[str, ...]] = []

    def toast(self, message: str, *, error: bool = False) -> None:
        del error
        self.toasts.append(message)

    def attempt(self, work: Callable[[], Any]) -> bool:
        try:
            work()
        except UserError as error:
            self.toasts.append(str(error))
            return False
        return True

    def in_background(
        self,
        work: Callable[[], Any],
        done: Callable[[Any], None],
        failed: Callable[[], None] = lambda: None,
    ) -> None:
        try:
            result = work()
        except UserError as error:
            self.toasts.append(str(error))
            failed()
            return
        done(result)

    def show_login(self, message: str = "", profile_id: str = "") -> None:
        self.shown.append(("login", message, profile_id))

    def show_link(self) -> None:
        self.shown.append(("link",))

    def show_create(self) -> None:
        self.shown.append(("create",))

    def show_give(self) -> None:
        self.shown.append(("give",))

    def show_licence(self) -> None:
        self.shown.append(("licence",))

    def show_theme(self) -> None:
        self.shown.append(("theme",))

    def show_main(self, tab: int = 0) -> None:
        self.shown.append(("main",) if tab == 0 else ("main", str(tab)))

    def go(self, place: str) -> None:
        self.shown.append(("go", place))

    def show_game(self, cabinet: Cabinet, *, tour: bool = False) -> None:
        self.shown.append(("game", cabinet.key, "tour") if tour else ("game", cabinet.key))

    def show_coin(self) -> None:
        self.shown.append(("coin",))


def children(node: object) -> list[object]:
    """Return a control's child controls."""
    found: list[object] = []
    for name in ("content", "controls", "title", "subtitle", "leading", "trailing", "actions"):
        child = getattr(node, name, None)
        for item in child if isinstance(child, list) else [child]:
            if item is not None and not isinstance(item, str):
                found.append(item)
    return found


def walk(control: object) -> list[object]:
    """Return ``control`` and everything inside it, depth first."""
    found = [control]
    for child in children(control):
        found += walk(child)
    return found


def texts(control: object) -> list[str]:
    """Return every piece of text shown in ``control``."""
    return [
        node.value
        for node in walk(control)
        if isinstance(node, ft.Text) and isinstance(node.value, str)
    ]


def lines(control: object) -> list[str]:
    """Return every line of words shown in ``control``, as :func:`texts` does.

    A line drawn with the coin's picture (:func:`~numbergoup.ui_mobile.views.pictures.coin_line`)
    is read back as one string, the picture as the coin sign.
    """
    found: list[str] = []

    def visit(node: object) -> None:
        if isinstance(node, ft.Row) and any(
            isinstance(piece, ft.Image) and piece.data == COIN_PICTURE for piece in node.controls
        ):
            found.append(
                "".join(
                    COIN if isinstance(piece, ft.Image) else str(getattr(piece, "value", ""))
                    for piece in node.controls
                )
            )
            return
        if isinstance(node, ft.Text) and isinstance(node.value, str):
            found.append(node.value)
        for child in children(node):
            visit(child)

    visit(control)
    return found


def find(control: object, kind: type, **attributes: object) -> Any:
    """Return the first control of ``kind`` inside ``control`` with the given attributes."""
    for node in walk(control):
        if isinstance(node, kind) and all(
            getattr(node, name, None) == value for name, value in attributes.items()
        ):
            return node
    raise AssertionError(f"No {kind.__name__} with {attributes}")


def check(control: object) -> None:
    """Run Flet's own checks on ``control`` and everything in it, as the page does on update.

    Raises:
        ValueError: as Flet would on a real page, for a control it refuses.
    """
    for node in walk(control):
        if isinstance(node, ft.BaseControl):
            node._before_update_safe()


def fire(handler: Any, event: Any = None) -> None:
    """Call a Flet event handler the way the page would (handlers are typed ``... | None``)."""
    handler(event)
