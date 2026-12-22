"""Magical Locks' tooltips, on the page every game shares.

The game's own (:class:`magicallocks.desktop.tips.StoneTips`) say what a stone is, and tell
nothing over any other game. The figures over the play belong to whichever game is on, so
theirs are put up and taken down here as games come and go.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from magicallocks.desktop.tips import StoneTips
from magicallocks.tips import LIVES_TIP, TRAPS_TIP

if TYPE_CHECKING:
    from arcadeshell.qt.page import GamePage


class LocksTips:
    """The tooltips on ``page`` while Magical Locks is on it."""

    def __init__(self, page: GamePage) -> None:
        """Listen for the pointer over the stones; the figures wait for :meth:`show`."""
        StoneTips(page)  # (kept by the page, its parent)
        self.bar = page.bar
        self.show(on=False)

    def show(self, *, on: bool) -> None:
        """Put up the figures' tips, or take them down (not ``on``: another game is there)."""
        for figure, tip in (
            (self.bar.score, TRAPS_TIP),
            (self.bar.score_caption, TRAPS_TIP),
            (self.bar.status, LIVES_TIP),
            (self.bar.status_caption, LIVES_TIP),
        ):
            figure.setToolTip(tip if on else "")
