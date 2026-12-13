"""Tooltips (Qt): item cards, like an RPG item's description, shown in the theme.

The tooltip's look (its background and the border in the highlight) is in
:func:`numbergoup.ui_qt.style.tooltip_stylesheet`. :func:`item` lays out an
:class:`~numbergoup.wording.item_cards.ItemCard` like an RPG item's description: a
coloured title, then what it is, what it does and a line of flavour.

Qt shows a widget's tooltip with that widget's own stylesheet, so a pill's colours (or
a label's) would colour its tooltip too. :class:`ThemedTips` shows every tooltip for the
nearest page or window with the app's stylesheet instead (which has the themed tooltip),
while still hiding it when the pointer leaves the widget. It also keeps to the Tooltips
setting (:mod:`numbergoup.ui_qt.tips`): none at Off, no flavour at Useful only, and at
Full a card of flavour for an element with no tooltip of its own.
"""

from __future__ import annotations

from html import escape

from PySide6.QtCore import QEvent, QObject, QPoint, QRect
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QToolTip, QWidget
from sketchkit.palette import Palette

from numbergoup.design import BODY_MEDIUM, TITLE_SMALL, roles
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.skills import Skill
from numbergoup.palette import rarity_colour, stat_colour
from numbergoup.ui_qt import tips
from numbergoup.ui_qt.pictures import with_coins
from numbergoup.wording.item_cards import ItemCard
from numbergoup.wording.tips import TipLevel


def _coined(text: str, size: int) -> str:
    """Return ``text`` escaped, with the coin's picture ``size`` pixels high for its signs."""
    return with_coins(escape(text), size, escaped=True)


def item(palette: Palette, card: ItemCard) -> str:
    """Return ``card`` as tooltip text, laid out like an RPG item's description.

    The title is bold in its rarity's or stat's colour (else the highlight), the kind
    and details are grey, effects green, the hint plain, and the flavour gold.
    """
    if isinstance(card.tone, Rarity):
        title_colour = rarity_colour(card.tone, palette)
    elif isinstance(card.tone, Skill):
        title_colour = stat_colour(card.tone, palette)
    else:
        title_colour = roles(palette).accent_text
    lines = [
        f'<span style="color: {title_colour}; font-weight: 700;'
        f' font-size: {TITLE_SMALL.size}px;">{_coined(card.title, TITLE_SMALL.size)}</span>'
    ]
    lines += [f'<span style="color: {palette.muted};">{escape(card.kind)}</span>'] * bool(
        card.kind
    )
    lines += [
        f'<span style="color: {palette.text};">{_coined(line, BODY_MEDIUM.size)}</span>'
        for line in card.details
    ]
    lines += [
        f'<span style="color: {palette.green};">{escape(line)}</span>' for line in card.effects
    ]
    if card.hint:
        lines.append(f'<span style="color: {palette.text};">{escape(card.hint)}</span>')
    if card.flavour:
        lines.append(
            f'<span style="color: {palette.amber}; font-style: italic;">'
            f"&ldquo;{escape(card.flavour)}&rdquo;</span>"
        )
    return f"<p style='white-space: pre;'>{'<br>'.join(lines)}</p>"


class ThemedTips(QObject):
    """An application event filter that shows each tooltip in its window's theme."""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt's name
        """Show ``watched``'s tooltip for its themed page, over the widget's own rectangle."""
        if (
            event.type() != QEvent.Type.ToolTip
            or not isinstance(event, QHelpEvent)
            or not isinstance(watched, QWidget)
        ):
            return False
        chosen = tips.level()
        if chosen is TipLevel.OFF:
            QToolTip.hideText()
            return True
        text = watched.toolTip()
        colours = tips.palette()
        if not text and chosen is TipLevel.FULL and colours is not None:
            card = tips.fallback(watched)
            text = item(colours, card) if card is not None else ""
        if chosen is TipLevel.USEFUL:
            text = tips.without_flavour(text)
        if not text:
            return False
        host = themed(watched)
        area = QRect(watched.mapTo(host, QPoint(0, 0)), watched.size())
        if QToolTip.isVisible() and QToolTip.text() != text:
            # Qt reuses a showing tooltip for the next and loses its padding then. Its own
            # hiding waits, so hide it now: Qt then makes the next one afresh, in the theme.
            for label in QApplication.topLevelWidgets():
                if label.objectName() == "qtooltip_label" and label.isVisible():
                    label.hide()
        QToolTip.showText(event.globalPos(), text, host, area)
        return True


def themed(widget: QWidget) -> QWidget:
    """Return the nearest page or window above ``widget`` styled with the app's stylesheet.

    That is the first ancestor whose stylesheet has the themed tooltip (a page, a dialog),
    or the window itself if none has.
    """
    current: QWidget | None = widget.parentWidget()
    while current is not None:
        if "QToolTip" in current.styleSheet():
            return current
        current = current.parentWidget()
    return widget.window()


def card(
    palette: Palette,
    title: str,
    *,
    kind: str = "",
    details: tuple[str, ...] = (),
    effects: tuple[str, ...] = (),
    hint: str = "",
    flavour: str = "",
) -> str:
    """Return an item card made here (a title, and any of the card's other lines)."""
    return item(palette, ItemCard(title, None, kind, details, effects, hint, flavour))
