"""A step on a quest's page (Qt): a box to tick it off, its title, details and your notes.

Ticking the box calls the page's ``toggle``; a right-click offers changing the
step, its notes, its marks, its milestone's settings, or deleting it. A locked step
(a milestone step, a critical one, or one sealed by a critical milestone) shows
``🔒`` and can't be ticked; its tooltip says what to do first. Web addresses
in the details are links, opened in the browser when clicked (the app itself
fetches nothing).
"""

from __future__ import annotations

import html
from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QVBoxLayout
from sketchkit.palette import Palette

from numbergoup.design import SPACE_S, SPACE_XS
from numbergoup.domain.quest_board import STEP_XP, Lock, Step
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.quest_board import linked, step_hints, step_title


def linked_html(text: str, colour: str) -> str:
    """Return ``text`` as rich text, its lines kept and its web addresses as links."""
    parts = []
    for piece, address in linked(text):
        shown = html.escape(piece)
        if address is None:
            parts.append(shown)
        else:
            href = html.escape(address, quote=True)
            parts.append(f'<a href="{href}" style="color: {colour};">{shown}</a>')
    return "".join(parts).replace("\n", "<br>")


class StepRow(QFrame):
    """One step: a tick box, its title (struck through once done), its details and notes."""

    def __init__(
        self,
        step: Step,
        toggle: Callable[[StepRow, bool], None],
        menu: Callable[[QPoint, Step], None],
        palette: Palette,
        lock: Lock | None = None,
    ) -> None:
        """Show ``step`` in ``palette``; ticking calls ``toggle`` and a right-click ``menu``.

        A step with a ``lock`` can't be ticked yet.
        """
        super().__init__()
        self.step = step
        self._palette = palette
        self.setObjectName("questStep")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda at: menu(self.mapToGlobal(at), self.step))
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE_S, SPACE_S, SPACE_S, SPACE_S)
        row.setSpacing(SPACE_S)
        self.box = QCheckBox()
        self.box.clicked.connect(lambda checked: toggle(self, bool(checked)))
        row.addWidget(self.box, 0, Qt.AlignmentFlag.AlignTop)

        # The column goes into the row before anything goes into it, so each label has the
        # row as its parent from the start: a label shown with no parent is a window of
        # its own, and on Windows making and unmaking those cost over a second a quest.
        words = QVBoxLayout()
        words.setSpacing(SPACE_XS)
        row.addLayout(words, 1)
        self.title = QLabel()
        self.title.setObjectName("stepTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        words.addWidget(self.title)
        self.details = QLabel(linked_html(step.details, palette.primary))
        self.details.setObjectName("small")
        self.details.setTextFormat(Qt.TextFormat.RichText)
        self.details.setWordWrap(True)
        self.details.setOpenExternalLinks(True)
        self.details.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        words.addWidget(self.details)
        self.details.setVisible(bool(step.details))
        self.notes = QLabel(f"✎ {step.notes}")
        self.notes.setObjectName("small")
        self.notes.setTextFormat(Qt.TextFormat.PlainText)
        self.notes.setWordWrap(True)
        self.notes.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.notes.setToolTip(
            card(palette, "Your notes", hint="Right-click the step, then Notes…, to change them.")
        )
        words.addWidget(self.notes)
        self.notes.setVisible(bool(step.notes))
        self.show_state(step, lock)

    def show_state(self, step: Step, lock: Lock | None) -> None:
        """Show whether ``step`` (this row's, as it is now) is done, its marks and ``lock``.

        The page calls it after a tick instead of building the row again, when the
        step's title, details and notes are as they were.
        """
        self.step = step
        palette = self._palette
        self.setToolTip(
            card(
                palette,
                step.title,
                kind="Quest step",
                details=step_hints(step, lock),
                hint="Right-click to change it, mark it, keep notes, or delete it.",
            )
        )
        self.title.setText(step_title(step, lock))
        self.box.setChecked(step.done is not None)
        self.box.setEnabled(step.done is not None or lock is None)
        if step.done:
            tip = card(palette, f"Done {step.done:%d %b %Y}", hint="Untick it to undo.")
        elif lock is not None:
            tip = card(palette, "Locked", details=(lock.text,))
        else:
            tip = card(palette, "Tick it off", effects=(f"+{STEP_XP} XP",))
        self.box.setToolTip(tip)
        set_kind(self.title, done=step.done is not None)
