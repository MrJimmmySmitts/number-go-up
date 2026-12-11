"""The rows the Coffers panel lists (Qt): a category's line, an entry, a planned category.

Each is a small widget, for a :class:`~numbergoup.ui_qt.widgets.row_list.RowList`.
Entries and planned categories call a menu function on a right-click.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import SPACE_XS
from numbergoup.domain.budget import BudgetLine, Category, Entry, Flow
from numbergoup.domain.money import format_amount
from numbergoup.ui_qt.style import set_kind
from numbergoup.ui_qt.widgets.tip import card
from numbergoup.wording.budget import category_text, entry_text, line_figures

BAR_STEPS = 1000


class LineRow(QWidget):
    """One category in the month: its name, a bar of how much is used, and the figures."""

    def __init__(self, line: BudgetLine, palette: Palette) -> None:
        """Show ``line`` in ``palette``."""
        super().__init__()
        self.line = line
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(SPACE_XS)
        self.name = QLabel(line.name)
        self.figures = QLabel(line_figures(line))
        self.figures.setObjectName("small")
        self.figures.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setObjectName("budget")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, BAR_STEPS)
        self.bar.setValue(round(min(line.share, 1.0) * BAR_STEPS))
        over = line.flow is Flow.SPENDING and line.left < 0
        set_kind(self.bar, flow=line.flow.value, over=over)
        for widget in (self.name, self.bar, self.figures):
            box.addWidget(widget)
        word = "came in" if line.flow is Flow.INCOME else "spent"
        figures = (
            f"{format_amount(line.actual)} {word} of {format_amount(line.planned)} planned"
            if line.in_plan
            else f"{format_amount(line.actual)} {word}; not in the plan"
        )
        self.setToolTip(
            card(
                palette,
                line.name,
                kind="Income" if line.flow is Flow.INCOME else "Spending",
                details=(figures, *(("Over the plan",) if over else ())),
            )
        )


class _MenuRow(QLabel):
    """A row of text with a right-click menu."""

    def __init__(
        self, text: str, kind: str, palette: Palette, menu: Callable[[QPoint], None]
    ) -> None:
        super().__init__(text)
        self.setWordWrap(True)
        self.setToolTip(card(palette, text, kind=kind, hint="Right-click to change or delete."))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda point: menu(self.mapToGlobal(point)))


class EntryRow(_MenuRow):
    """One entry of money in or out, with a menu to change or delete it."""

    def __init__(
        self, entry: Entry, palette: Palette, menu: Callable[[QPoint, Entry], None]
    ) -> None:
        """Show ``entry``; a right-click calls ``menu`` with the point and the entry."""
        super().__init__(entry_text(entry), "Entry", palette, lambda at: menu(at, self.entry))
        self.entry = entry


class CategoryRow(_MenuRow):
    """One planned category, with a menu to change or delete it."""

    def __init__(
        self, category: Category, palette: Palette, menu: Callable[[QPoint, Category], None]
    ) -> None:
        """Show ``category``; a right-click calls ``menu`` with the point and the category."""
        super().__init__(
            category_text(category),
            "Planned category",
            palette,
            lambda at: menu(at, self.category),
        )
        self.category = category
