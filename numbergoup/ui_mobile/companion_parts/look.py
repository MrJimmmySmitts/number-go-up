"""The phone's look: its theme (a background and a highlight) and its Animations level.

:class:`Look` is the part of the companion the phone's Theme screen uses. Like on the
desktop, these are settings of this device only: they are stored in the open profile
but never synced, so the phone and the computer can each look their own way.
"""

from __future__ import annotations

from sketchkit.palette import Palette

from numbergoup.motion import MOTION_SETTING, Motion, motion_named
from numbergoup.palette import (
    BACKGROUND_SETTING,
    DEFAULT_THEME,
    HIGHLIGHT_SETTING,
    Background,
    Highlight,
    background_named,
    highlight_named,
    theme,
)
from numbergoup.service.book import Book
from numbergoup.ui_mobile.companion_parts.open_profile import OpenProfile


class Look(OpenProfile):
    """The phone's theme and Animations level (a part of the companion)."""

    def colours(self) -> Palette:
        """Return the open profile's theme on this phone (the default before one is open)."""
        if self.profile is None:
            return DEFAULT_THEME
        return self._with_book(
            lambda book: theme(
                background_named(book.setting(BACKGROUND_SETTING, "")),
                highlight_named(book.setting(HIGHLIGHT_SETTING, "")),
            )
        )

    def set_theme(self, background: Background, highlight: Highlight) -> None:
        """Keep ``background`` and ``highlight`` as this phone's theme."""

        def store(book: Book) -> None:
            book.set_setting(BACKGROUND_SETTING, background.value)
            book.set_setting(HIGHLIGHT_SETTING, highlight.value)

        self._with_book(store)

    def motion(self) -> Motion:
        """Return how much this phone animates (Full until it's chosen)."""
        if self.profile is None:
            return Motion.FULL
        return self._with_book(
            lambda book: motion_named(book.setting(MOTION_SETTING, ""), Motion.FULL)
        )

    def set_motion(self, level: Motion) -> None:
        """Keep ``level`` as how much this phone animates."""
        self._with_book(lambda book: book.set_setting(MOTION_SETTING, level.value))
