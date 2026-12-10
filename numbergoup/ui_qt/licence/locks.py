"""Which Town Square panels the full version unlocks, and locking them while it isn't.

A locked panel keeps showing what it holds, under a notice line that opens the
Full version window; clicks and typing in it are held back
(:class:`~numbergoup.ui_qt.licence.view_only.ViewOnly`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.licensing import Feature
from numbergoup.square.layout import PanelKind
from numbergoup.ui_qt.licence.view_only import ViewOnly
from numbergoup.wording.licence import LOCKED_TIP, locked_text

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from PySide6.QtCore import QObject

    from numbergoup.ui_qt.square.slot import PanelSlot

FEATURE_OF = {
    PanelKind.CALENDAR: Feature.CALENDAR,
    PanelKind.BUDGET: Feature.COFFERS,
    PanelKind.QUEST_BOARD: Feature.QUEST_BOARD,
    PanelKind.QUESTS: Feature.GAMES,
}
"""The panels that are part of the full version, and the feature each one is."""


class PanelLocks:
    """Locks the panels whose features aren't unlocked, and unlocks them again."""

    def __init__(self, open_licence: Callable[[], None]) -> None:
        """Lock panels; ``open_licence`` shows the Full version window (a notice was clicked)."""
        self._view_only = ViewOnly()
        self._open = open_licence

    def keep_with(self, owner: QObject) -> None:
        """Keep the filter that holds clicks back only as long as ``owner`` (the grid)."""
        self._view_only.setParent(owner)

    def apply(self, slots: Iterable[PanelSlot], locked: frozenset[Feature]) -> None:
        """Lock each slot whose panel is a ``locked`` feature; unlock the rest."""
        for slot in slots:
            feature = FEATURE_OF.get(slot.kind)
            is_locked = feature is not None and feature in locked
            notice = f"🔒  {locked_text(feature)}" if feature and is_locked else ""
            slot.set_notice(notice, LOCKED_TIP)
            slot.on_notice = self._open
            self._view_only.set_locked(slot.panel, is_locked)

    def is_locked(self, slot: PanelSlot) -> bool:
        """Return whether ``slot``'s panel is locked."""
        return self._view_only.is_locked(slot.panel)
